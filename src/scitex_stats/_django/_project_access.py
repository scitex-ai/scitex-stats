"""Request-scoped authorization and directory access for calculator projects."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Optional, Protocol, runtime_checkable

# PS-233: `scitex-sdk UI` is a `[server]`-only distribution. This module is the
# project-scope surface — it has no meaning without the SDK — so the guard
# FAILS LOUDLY with the extra to install instead of silently degrading.
try:
    from scitex_sdk.ui.project_scope import (
        PROJECT_QUERY_PARAM,
        LocalProjectProvider,
        resolve_project,
    )
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django._projects needs scitex-sdk UI, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

# Where standalone looks for projects. Overridable so tests — and users whose
# data lives elsewhere — do not have to write into $HOME.
ROOT_ENV = "SCITEX_STATS_PROJECTS_ROOT"
DEFAULT_ROOT = Path.home() / ".scitex" / "stats" / "projects"

# Project IDs and filenames are single, bounded ASCII components.
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def is_safe_name(name: Optional[str]) -> bool:
    """True for a single, strict path component."""
    return bool(name) and bool(SAFE_NAME.match(str(name)))


# The host registers where its projects' files live — and who may write them —
# through this setting (a dotted path to a request-aware storage capability).
STORAGE_SETTING = "SCITEX_PROJECT_STORAGE"

# The app's own "stateless" switch. Absence of ?project= is NOT enough to
# mean Quick analysis: the SDK precedence resumes the LAST VISITED project in
# that case, so a page the user believes stateless would still resolve a
# project server-side and accept writes. `?quick=1` says it explicitly.
QUICK_PARAM = "quick"
TRUTHY = ("1", "true", "yes", "on")


def projects_root() -> Path:
    """The standalone projects root (``SCITEX_STATS_PROJECTS_ROOT``, else the default)."""
    configured = os.environ.get(ROOT_ENV, "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_ROOT


class StandaloneProjectProvider(LocalProjectProvider):
    """The local-folder provider, reading the projects root when CONSTRUCTED.

    A CLASS, not a factory function, because ``host_project_provider()``
    resolves ``SCITEX_PROJECT_PROVIDER`` by importing the dotted path and
    treats anything that is not a class as an already-built instance — handing
    it a function silently produced an object that is not a provider at all
    (caught by the standalone-shell test, which renders through the real
    settings module).
    """

    def __init__(self) -> None:
        super().__init__(projects_root())


def provider(request: Any = None) -> Any:
    """The provider this REQUEST must ask: the HOST's, else the local one.

    The hub owns project scope and authorization; asking the local folder root
    in a hub mount would read a directory the host never authorized. The
    request is threaded through every call so a host provider can decide per
    caller (its ``list_projects(request)`` is the authorization).
    """
    # PS-233: `scitex-sdk UI` is `[server]`-only; guarded (unreachable when it is
    # absent — the module import already raised — but the guard is the contract).
    try:
        from scitex_sdk.ui.project_scope import host_project_provider
    except ImportError as exc:
        raise ImportError(
            "scitex_stats._django._projects needs scitex-sdk UI, which is not installed. "
            "Install the optional stack: pip install 'scitex-stats[server]'"
        ) from exc

    host = host_project_provider()
    return host if host is not None else StandaloneProjectProvider()


def current_project_id(request: Any) -> Optional[str]:
    """The project this request resolves to, or ``None`` so the picker shows.

    ``resolve_project`` implements the precedence but does NOT read the request
    itself, so the caller hands it the explicit pick: the picker navigates with
    ``?project=<id>`` (the SDK's own ``data-navigate`` default). No project means
    STATELESS: Quick analysis is exactly this state, which is why persistence is
    refused when it is absent.
    """
    getter = getattr(request, "GET", None)
    if (
        getter is not None
        and str(getter.get(QUICK_PARAM) or "").strip().lower() in TRUTHY
    ):
        # Stateless, explicitly: no project is resolved even if one was visited.
        return None
    explicit = (
        (getter.get(PROJECT_QUERY_PARAM) or "").strip() if getter is not None else ""
    )
    return resolve_project(request, provider(request), explicit=explicit or None)


def authorized_project(project_id: Optional[str], request: Any = None) -> Optional[Any]:
    """The provider's entry for ``project_id``, or ``None``.

    The listing is asked WITH the request, so a host provider that filters by
    caller answers for that caller only. An id it does not list has no entry
    here, and therefore no directory: callers cannot fall back to the stored
    project.
    """
    if not project_id:
        return None
    for entry in provider(request).list_projects(request):
        if entry.id == project_id:
            return entry
    return None


@runtime_checkable
class ProjectStorage(Protocol):
    """Where an authorized project's files live, and whether THIS request may write.

    A separate capability from :class:`ProjectProvider`, because the provider's
    entries are a *listing*: the hub lists read-only collaborators too, and its
    ``ProjectEntry.detail`` is display metadata (the owner's username), not a
    path. Reading either as a filesystem path fails or resolves an unrelated
    directory that merely shares the project's name.
    """

    def project_path(self, project_id: str, request: Any) -> Optional[Path]:
        """The project's storage root, or ``None`` when this request has none."""
        ...

    def can_write(self, project_id: str, request: Any) -> bool:
        """True when this request may WRITE into the project — read is not write."""
        ...


class StandaloneProjectStorage:
    """Local folders: the project is ``<root>/<id>`` and the local user owns it.

    The path is returned UNRESOLVED on purpose: the root open is what refuses a
    symlinked project directory (``O_NOFOLLOW``), and containment comes from the
    id being a single safe component. Resolving here would follow exactly the
    link the root open exists to refuse.
    """

    def project_path(self, project_id: str, request: Any = None) -> Optional[Path]:
        if not is_safe_name(project_id):
            return None
        return projects_root() / str(project_id)

    def can_write(self, project_id: str, request: Any = None) -> bool:
        return True


class NoHostStorage:
    """A host is installed but supplied no usable storage: refuse everything.

    Falling back to the standalone local root here is exactly what a hostile
    setup wants: a host that lists one read-only project would otherwise resolve
    to a same-named, WRITABLE folder under ``SCITEX_STATS_PROJECTS_ROOT``.
    """

    def project_path(self, project_id: str, request: Any = None) -> Optional[str]:
        return None

    def can_write(self, project_id: str, request: Any = None) -> bool:
        return False


def _method_of(candidate: Any, name: str) -> Any:
    """The named callable on ``candidate``, or ``None``.

    ``getattr(obj, name, None)`` only swallows ``AttributeError``: a property or
    other descriptor that RAISES while being read propagates straight out of the
    inspection and becomes a 500. Inspection is not the place to discover that
    host code is broken — a raising descriptor means "not a capability".
    """
    try:
        attribute = getattr(candidate, name, None)
    except Exception:  # noqa: BLE001 - a hostile descriptor is a refusal, not a crash
        return None
    return attribute if callable(attribute) else None


def _is_capability(candidate: Any) -> bool:
    """True when ``candidate`` is a USABLE capability INSTANCE.

    Two traps this closes. ``isinstance`` against a runtime-checkable Protocol only
    proves the NAMES exist — an object whose ``can_write`` is the string
    ``"false"`` passes it and then explodes when called, so the methods must be
    callable. And a CLASS is not an instance: its methods are callable
    (unbound), so a class would pass too, and every call would then raise
    missing-``self``. Classes are instantiated by :func:`_capability`, never
    returned from here.
    """
    if isinstance(candidate, type):
        return False
    return all(
        _method_of(candidate, name) is not None
        for name in ("project_path", "can_write")
    )


def _capability(candidate: Any) -> Any:
    """Turn a registration into a storage capability, or ``None``.

    A dotted path may name a CLASS (the documented form) or an instance. A class
    must be instantiated FIRST — ``_is_capability`` would also match a class
    object, whose every call is then a missing-``self`` ``TypeError``. Exactly ONE
    factory hop is taken: a factory that returns another class is REJECTED rather
    than recursively instantiated, because each extra hop is another chance to end
    up holding something that is not the capability anyone registered.
    """
    if _is_capability(candidate):
        return candidate
    if isinstance(candidate, type) or callable(candidate):
        try:
            built = candidate()
        except Exception:  # noqa: BLE001 - a broken registration refuses, it never crashes a request
            return None
        return built if _is_capability(built) else None
    return None


def _capability_path(
    store: Any, project_id: Optional[str], request: Any
) -> Optional[str]:
    """The path this capability gives for ``project_id``, or ``None``.

    A capability is host code: if it raises — or hands back something that only
    LOOKS like a path — the app refuses. ``os.fspath`` is guarded too, because a
    custom ``__fspath__`` is host code that can raise, and its result must be a
    ``str`` (a ``bytes`` path is not something this app will open).
    """
    method = _method_of(store, "project_path")
    if method is None:
        return None
    try:
        answer = method(str(project_id), request)
        # EXACT plain ``str``: a str SUBCLASS is host code too — ``os.fspath`` hands
        # the subclass straight back, so any overridden method would run inside every
        # later path operation.
        if type(answer) is str:
            return answer
        if isinstance(answer, os.PathLike):
            resolved = os.fspath(answer)
            return resolved if type(resolved) is str else None
    except Exception:  # noqa: BLE001 - a broken capability refuses; it does not 500 the app
        return None
    return None


def _capability_allows_write(
    store: Any, project_id: Optional[str], request: Any
) -> bool:
    """True only for an explicit, literal ``True`` from the capability.

    ``bool(answer)`` is not enough: the string ``"false"`` is truthy, and it
    authorized a write to a read-only project before this check existed.
    """
    method = _method_of(store, "can_write")
    if method is None:
        return False
    try:
        answer = method(str(project_id), request)
    except Exception:  # noqa: BLE001 - same rule: a broken capability refuses
        return False
    return answer is True


def storage(request: Any = None) -> Any:
    """The request-aware storage capability: the host's, else the local one.

    With a HOST provider installed only the host may say where files are, and a
    missing or unusable host capability fails CLOSED (``NoHostStorage``) rather
    than falling through to local folders; a broken registration is treated the
    same way instead of crashing the request.
    """
    # PS-233: `django` is `[server]`-only; guarded (unreachable when it is
    # absent — the module import already raised — but the guard is the contract).
    try:
        from django.conf import settings
        from django.utils.module_loading import import_string
    except ImportError as exc:
        raise ImportError(
            "scitex_stats._django._projects needs Django, which is not installed. "
            "Install the optional stack: pip install 'scitex-stats[server]'"
        ) from exc

    host = provider(request)
    fallback = (
        NoHostStorage()
        if not isinstance(host, LocalProjectProvider)
        else StandaloneProjectStorage()
    )

    dotted = str(getattr(settings, STORAGE_SETTING, "") or "").strip()
    if dotted:
        try:
            registered = import_string(dotted)
        except Exception:  # noqa: BLE001 - a broken registration refuses, never crashes a request
            return fallback
        return _capability(registered) or fallback

    if isinstance(host, LocalProjectProvider):
        return StandaloneProjectStorage()
    return _capability(host) or fallback


def can_write(project_id: Optional[str], request: Any = None) -> bool:
    """True only when the request resolves a project AND may write into it."""
    if not project_id or authorized_project(project_id, request) is None:
        return False
    return _capability_allows_write(storage(request), project_id, request)


def _open_path_no_follow(path: str) -> Optional[int]:
    """Walk ``path`` from the filesystem root, opening EVERY component no-follow.

    Refusing only the final component left the ancestors: a replaced parent
    directory (a symlink) redirected the whole traversal into another project
    while every child check still passed. So the walk starts at ``/`` and no
    component is ever followed — a symlink at any level is a refusal.

    Malformed strings are refusals as well, at the BOUNDARY they are malformed at:
    an embedded NUL raises ``ValueError`` from ``os.open`` and an unpaired
    surrogate raises ``UnicodeEncodeError``, neither of which is an ``OSError`` —
    both used to escape as a 500 instead of a refusal.
    """
    try:
        components = [
            part
            for part in os.path.normpath(os.path.abspath(path)).split(os.sep)
            if part
        ]
    except (OSError, ValueError, UnicodeError):
        return None
    try:
        current = os.open(os.sep, os.O_RDONLY | os.O_DIRECTORY)
    except OSError:
        return None
    for component in components:
        try:
            nxt = os.open(
                component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current
            )
        except (OSError, ValueError, UnicodeError):
            os.close(current)
            return None
        os.close(current)
        current = nxt
    return current


def _project_dir_fd(project_id: Optional[str], request: Any = None) -> Optional[int]:
    """An O_DIRECTORY descriptor for the authorized project, or ``None``.

    The descriptor — not a path string — is what every later operation is
    anchored to, which is what removes the resolve-then-open race: once this fd
    exists, a name can only ever resolve inside this directory. The path comes
    from the storage CAPABILITY, never from the provider entry, and the walk to
    it refuses a symlink at any level.
    """
    entry = authorized_project(project_id, request)
    if entry is None:
        return None
    path = _capability_path(storage(request), project_id, request)
    if not path:
        return None
    return _open_path_no_follow(str(path))


def _open_child_dir(parent_fd: int, name: str, create: bool = False) -> Optional[int]:
    """O_DIRECTORY|O_NOFOLLOW descriptor for a single child directory."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    if create:
        try:
            os.mkdir(name, dir_fd=parent_fd)
        except FileExistsError:
            pass
        except OSError:
            return None
    try:
        return os.open(name, flags, dir_fd=parent_fd)
    except OSError:
        return None
