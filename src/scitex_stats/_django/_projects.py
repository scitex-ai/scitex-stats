#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Standalone project provider + the project-default file contract.

The Statistics app is project-scoped (manifest ``"scope": "project"``), so it
renders the picker itself and asks a PROVIDER for the projects. In the hub the
host registers its own provider through ``SCITEX_PROJECT_PROVIDER`` /
``SCITEX_PROJECT_PROVIDER_URL`` and OWNS authorization — every call here is
request-aware so a host provider can answer per caller. Standalone has no host
provider, so :class:`StandaloneProjectProvider` lists local folders.

Filesystem rules, all enforced on DESCRIPTORS rather than paths:

* a project id the provider does not list for THIS request has no directory at
  all (fail-closed, and the provider is asked with the request);
* names are single components from a strict ASCII pattern — no separators, no
  dots-only, bounded length;
* project roots are opened from their TRUSTED PARENT with ``O_NOFOLLOW``, so an
  authorized root that is itself a symlink is refused instead of crossing into
  another project;
* children are opened ``O_NOFOLLOW`` relative to the project directory's file
  descriptor, so a symlink cannot smuggle a read or write out of the project
  (and there is no resolve-then-open window to race: the descriptor is the
  anchor, not a path string);
* writes reserve the artifact name with ``os.link`` — which fails rather than
  overwrites — after the bytes are complete, so two writers racing for the same
  name cannot both report it, neither loses its payload, and no reader ever sees
  a partial artifact. An existing artifact takes the next free ``.vN`` suffix;
* the bytes have to BE what the extension promises (JSON parses, PNG has the PNG
  magic, SVG starts as XML), because a name is a promise later readers trust.

Where a project's files live is asked of an explicit, request-aware STORAGE
capability — never ``ProjectEntry.detail``, which the SDK defines as display
metadata (the hub puts the owner's username there, not a path).
"""

from __future__ import annotations

import base64
import binascii
import itertools
import json
import os
import stat
import time
from typing import Any, Dict, List, Optional

from ._figure_version import ENOUGH as FIGURE_START
from ._project_access import DEFAULT_ROOT as DEFAULT_ROOT
from ._project_access import PROJECT_QUERY_PARAM as PROJECT_QUERY_PARAM
from ._project_access import QUICK_PARAM as QUICK_PARAM
from ._project_access import ROOT_ENV as ROOT_ENV
from ._project_access import STORAGE_SETTING as STORAGE_SETTING
from ._project_access import TRUTHY as TRUTHY
from ._project_access import NoHostStorage as NoHostStorage
from ._project_access import ProjectStorage as ProjectStorage
from ._project_access import StandaloneProjectProvider as StandaloneProjectProvider
from ._project_access import StandaloneProjectStorage as StandaloneProjectStorage
from ._project_access import (
    _open_child_dir,
    _project_dir_fd,
)
from ._project_access import authorized_project as authorized_project
from ._project_access import can_write as can_write
from ._project_access import current_project_id as current_project_id
from ._project_access import is_safe_name as is_safe_name
from ._project_access import projects_root as projects_root
from ._project_access import provider as provider
from ._project_access import storage as storage

# Project-default mode accepts exactly the formats the app can analyse.
DATA_EXTENSIONS = (".csv", ".tsv")
# One import must stay a browser-sized payload; larger files are refused with a
# legible error rather than half-loaded.
MAX_IMPORT_BYTES = 5 * 1024 * 1024

# Strict per-kind write policy: which extension each kind may carry, and its
# size cap. A kind is not a free-form string — it selects one of these rows, so
# "results" can never be written as an .html or an unbounded blob.
KIND_POLICY: Dict[str, Dict[str, int]] = {
    "results": {".json": 2 * 1024 * 1024},
    "provenance": {".json": 2 * 1024 * 1024},
    "config": {".json": 1 * 1024 * 1024},
    "plots": {
        ".png": 8 * 1024 * 1024,
        ".svg": 8 * 1024 * 1024,
        ".json": 2 * 1024 * 1024,
    },
}
SAVE_KINDS = tuple(KIND_POLICY)
ARTIFACT_DIR = "stats"
MAX_REPORT_BYTES = 16 * 1024 * 1024

# The bound is on the FINAL name, and every save reserves room for a version
# suffix: a 64-character name is fine for the first save and then has nowhere to
# go, which would silently lose the second save's payload. So the base name must
# leave room for ".vNNN".
MAX_NAME = 64
VERSION_ROOM = len(".v999")


def _candidates(name: str):
    """``name``, then ``<stem>.v2<ext>``, ``<stem>.v3<ext>``, … in order.

    Every candidate stays within the name bound because the base name already
    left ``VERSION_ROOM`` for the suffix (checked at the API boundary).
    """
    stem, ext = os.path.splitext(name)
    yield name
    for version in range(2, 1000):
        yield f"{stem}.v{version}{ext}"


def _unlink(name: str, dir_fd: int) -> None:
    try:
        os.unlink(name, dir_fd=dir_fd)
    except OSError:
        pass


def _svg_is_valid(body: bytes) -> bool:
    """An SVG must parse, be in the SVG namespace, and carry no DTD.

    A name is not a format: ``<svg-not-svg>bad</svg-not-svg>`` and
    ``<x:svg xmlns:x="urn:not-svg"/>`` both look like SVG and were accepted
    before. The root must be bare ``svg`` (HTML-style, no namespace) or
    ``{http://www.w3.org/2000/svg}svg`` — any OTHER namespace is a different
    document type wearing the same local name. A DOCTYPE/ENTITY declaration is the
    shape that makes an XML parser do more than read.
    """
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        return False
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        return False
    from xml.etree import ElementTree

    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return False
    return root.tag in ("svg", "{http://www.w3.org/2000/svg}svg")


def _content_is_wrong(extension: str, body: bytes) -> bool:
    """True when ``body`` is not the content its extension promises.

    A name is a promise every later reader trusts: a ``.json`` result that is not
    JSON, or a ``.png`` plot that is not a PNG, is a corrupt artifact wearing a
    valid name.
    """
    if extension == ".json":
        try:
            json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return True
        return False
    if extension == ".png":
        return not body.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".svg":
        return not _svg_is_valid(body)
    return False


def list_data_files(
    project_id: Optional[str], request: Any = None
) -> Optional[List[Dict[str, Any]]]:
    """The project's authorized CSV/TSV files, or ``None`` when not authorized."""
    dir_fd = _project_dir_fd(project_id, request)
    if dir_fd is None:
        return None
    try:
        names = os.listdir(dir_fd)
    except OSError:
        return None
    finally:
        os.close(dir_fd)

    files = []
    for name in sorted(names, key=str.lower):
        if (
            not is_safe_name(name)
            or os.path.splitext(name)[1].lower() not in DATA_EXTENSIONS
        ):
            continue
        dir_fd = _project_dir_fd(project_id, request)
        if dir_fd is None:
            return None
        try:
            # follow_symlinks=False + S_ISREG: a symlink is not a data file.
            info = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
        except OSError:
            continue
        finally:
            os.close(dir_fd)
        if not stat.S_ISREG(info.st_mode):
            continue
        files.append(
            {
                "name": name,
                "size": info.st_size,
                "modified": time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ", time.gmtime(info.st_mtime)
                ),
            }
        )
    return files


def read_data_file(
    project_id: Optional[str], name: str, request: Any = None
) -> Optional[str]:
    """The text of one authorized project data file, or ``None``.

    ``None`` covers every refusal (unknown/unauthorized project, unsafe name,
    wrong format, symlink, missing, oversized) so a caller cannot tell "not
    authorized" from "not there" — the same information a hostile caller wants.
    """
    if (
        not is_safe_name(name)
        or os.path.splitext(str(name))[1].lower() not in DATA_EXTENSIONS
    ):
        return None
    dir_fd = _project_dir_fd(project_id, request)
    if dir_fd is None:
        return None
    try:
        # O_NOFOLLOW: a symlinked name is refused outright rather than followed.
        file_fd = os.open(str(name), os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dir_fd)
    except OSError:
        return None
    finally:
        os.close(dir_fd)
    try:
        info = os.fstat(file_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_IMPORT_BYTES:
            return None
        chunks = []
        while True:
            chunk = os.read(file_fd, 1 << 20)
            if not chunk:
                break
            chunks.append(chunk)
    except OSError:
        return None
    finally:
        os.close(file_fd)
    return b"".join(chunks).decode("utf-8", errors="replace")


#: So many saved files of one kind are read for one page, the newest first.
MAX_SAVED_READ = 50


def _saved(
    project_id: Optional[str],
    request: Any,
    kind: str,
    extension: str,
    length: int,
    *,
    filename: Optional[str] = None,
    size_limit: Optional[int] = None,
) -> List[tuple]:
    """``[(name, first bytes)]`` of what the page saved, the newest first.

    Empty for every refusal, like :func:`read_data_file`. No link is followed.
    """
    dir_fd = _project_dir_fd(project_id, request)
    if dir_fd is None:
        return []
    fds = [dir_fd]
    try:
        for folder in (ARTIFACT_DIR, kind):
            child = _open_child_dir(fds[-1], folder)
            if child is None:
                return []
            fds.append(child)
        cap = KIND_POLICY[kind][extension] if size_limit is None else size_limit
        files = []
        names = os.listdir(fds[-1]) if filename is None else (filename,)
        for name in names:
            if not is_safe_name(name) or not name.lower().endswith(extension):
                continue
            info = os.stat(name, dir_fd=fds[-1], follow_symlinks=False)
            if stat.S_ISREG(info.st_mode) and info.st_size <= cap:
                files.append((info.st_mtime, name))
        found = []
        for _modified, name in sorted(files, reverse=True)[:MAX_SAVED_READ]:
            fd = os.open(
                name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fds[-1]
            )
            with os.fdopen(fd, "rb") as handle:
                info = os.fstat(handle.fileno())
                if stat.S_ISREG(info.st_mode) and info.st_size <= cap:
                    found.append((name, handle.read(length)))
        return found
    except OSError:
        return []
    finally:
        for fd in fds:
            os.close(fd)


def saved_results(project_id: Optional[str], request: Any = None) -> List[tuple]:
    """``[(name, text)]`` of the results the page saved, the newest first."""
    cap = KIND_POLICY["results"][".json"]
    found = _saved(project_id, request, "results", ".json", cap)
    return [(name, body.decode("utf-8", errors="replace")) for name, body in found]


def saved_figures(project_id: Optional[str], request: Any = None) -> List[tuple]:
    """``[(name, start of the file)]`` of the figures the page saved, the newest first."""
    return _saved(project_id, request, "plots", ".png", FIGURE_START)


def saved_plot_path(project_id: str, path: Any, request: Any) -> Optional[str]:
    """Verify a project-relative reference to a saved PNG within this project."""
    prefix = f"{ARTIFACT_DIR}/plots/"
    if not isinstance(path, str) or not path.startswith(prefix):
        return None
    name = path[len(prefix) :]
    plots = _saved(project_id, request, "plots", ".png", 8, filename=name)
    return path if plots and not _content_is_wrong(".png", plots[0][1]) else None


def saved_report_bytes(project_id: str, path: str, request: Any) -> Optional[bytes]:
    """Read a single generated report through the active project capability."""
    prefix = f"{ARTIFACT_DIR}/reports/"
    if not path.startswith(prefix):
        return None
    reports = _saved(
        project_id,
        request,
        "reports",
        ".pdf",
        MAX_REPORT_BYTES + 1,
        filename=path[len(prefix) :],
        size_limit=MAX_REPORT_BYTES,
    )
    return reports[0][1] if reports else None


# Temp names must be unique per WRITER, not per process: two threads saving the
# same artifact in one process would otherwise collide on the temp file itself
# (O_EXCL) and one of them would lose its payload.
_TEMP_COUNTER = itertools.count()


def _write_bytes(dir_fd: int, name: str, payload: bytes) -> Optional[str]:
    """Write ``payload`` under a never-used name, reserving that name atomically.

    The name is claimed with ``os.link``, which fails with ``EEXIST`` instead of
    overwriting, so two writers racing for the same artifact cannot both report
    it and neither loses its payload — the loser simply takes the next free
    version. The bytes are complete (and fsynced) before the name exists, so no
    reader ever sees a half-written artifact, and the temporary file never
    outlives the call.
    """
    temp = f".{name}.tmp.{os.getpid()}.{next(_TEMP_COUNTER)}"
    try:
        fd = os.open(
            temp,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=dir_fd,
        )
    except OSError:
        return None
    try:
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("short write")
            view = view[written:]
        os.fsync(fd)
    except OSError:
        os.close(fd)
        _unlink(temp, dir_fd)
        return None
    os.close(fd)

    for candidate in _candidates(name):
        try:
            os.link(temp, candidate, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
        except FileExistsError:
            continue
        except OSError:
            break
        _unlink(temp, dir_fd)
        return candidate
    _unlink(temp, dir_fd)
    return None


def save_artifact(
    project_id: Optional[str],
    kind: str,
    name: str,
    payload: Any,
    payload_base64: Optional[str] = None,
    request: Any = None,
) -> Optional[Dict[str, Any]]:
    """Write one artifact into ``<project>/stats/<kind>/`` and describe it.

    Returns ``None`` for every refusal: no active project or a read-only one
    (the write capability is asked separately — the hub lists read-only
    collaborators too, so a listing is not write authority), unknown kind, a name
    or extension outside that kind's policy, a name with no room for the version
    suffix, invalid base64, a payload over the kind's cap, or bytes that are not
    what the extension promises. A successful write keeps the bytes it validated
    and reserves its name atomically.
    """
    policy = KIND_POLICY.get(str(kind))
    if policy is None or not is_safe_name(name):
        return None
    safe_name = str(name)
    if len(safe_name) + VERSION_ROOM > MAX_NAME:
        # Room for the version suffix is part of the policy: a name that cannot
        # be versioned would silently lose the SECOND save's payload.
        return None
    extension = os.path.splitext(safe_name)[1].lower()
    cap = policy.get(extension)
    if cap is None:
        return None

    if payload_base64 is not None:
        try:
            body = base64.b64decode(payload_base64, validate=True)
        except (binascii.Error, ValueError):
            return None
    else:
        text = (
            payload
            if isinstance(payload, str)
            else json.dumps(payload, indent=2, sort_keys=True, default=str)
        )
        body = text.encode("utf-8")
    if len(body) > cap or _content_is_wrong(extension, body):
        return None
    return _save_artifact_bytes(project_id, str(kind), safe_name, body, request)


def save_report(project_id: str, data: bytes, request: Any) -> Optional[Dict[str, Any]]:
    """Store a PDF generated by the report renderer in the authorized project."""
    if len(data) > MAX_REPORT_BYTES or not data.startswith(b"%PDF-"):
        return None
    return _save_artifact_bytes(project_id, "reports", "report.pdf", data, request)


def _save_artifact_bytes(project_id, kind, safe_name, body, request):
    if not can_write(project_id, request):
        return None
    dir_fd = _project_dir_fd(project_id, request)
    if dir_fd is None:
        return None
    try:
        artifact_fd = _open_child_dir(dir_fd, ARTIFACT_DIR, create=True)
        if artifact_fd is None:
            return None
        try:
            kind_fd = _open_child_dir(artifact_fd, str(kind), create=True)
        finally:
            os.close(artifact_fd)
        if kind_fd is None:
            return None
        try:
            written = _write_bytes(kind_fd, safe_name, body)
        finally:
            os.close(kind_fd)
    finally:
        os.close(dir_fd)
    if written is None:
        return None
    return {
        "project": project_id,
        "kind": kind,
        "name": written,
        "path": f"{ARTIFACT_DIR}/{kind}/{written}",
        "bytes": len(body),
    }


# EOF
