#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Report endpoints: build the bundled PDF, download it, or save it to the host's Files.

Saving requires an explicit host service: ``settings.SCITEX_APP_SAVE_TO_FILES``
(a dotted path to ``save(user, filename, data) -> Path``). The optional
``SCITEX_APP_FILES_USER_ROOT`` callback makes the saved path relative to the
user's root; ``SCITEX_APP_FILES_URL`` supplies the Files navigation link.
Without a configured saver, the Save button stays hidden and the endpoint
answers 501. The host service owns the Downloads destination.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional, Tuple

# PS-233: `django` is a `[server]`-only distribution. This module is a Django
# view set — it has no meaning without the framework — so the guard FAILS
# LOUDLY with the extra to install instead of silently degrading.
try:
    from django.conf import settings
    from django.http import HttpResponse, JsonResponse
    from django.utils.module_loading import import_string
    from django.utils.translation import gettext as _
    from django.views.decorators.csrf import csrf_exempt
    from django.views.decorators.http import require_GET, require_POST
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django._report_views needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

MAX_VALUES = 100_000


def _import(path: Optional[str]) -> Optional[Callable]:
    if not path:
        return None
    try:
        service = import_string(path)
        return service if callable(service) else None
    except (ImportError, AttributeError):
        return None


def files_saver() -> Optional[Callable]:
    return _import(getattr(settings, "SCITEX_APP_SAVE_TO_FILES", None))


def _pdf_available() -> bool:
    from scitex_stats.reporting._pdf import pdf_renderer

    return pdf_renderer() is not None


def _payload(
    request, project=None
) -> Tuple[Optional[Dict[str, Any]], Optional[JsonResponse]]:
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None, JsonResponse({"error": _("Invalid request body.")}, status=400)
    if not isinstance(body, dict):
        return None, JsonResponse({"error": _("Invalid request body.")}, status=400)
    if project is not None and body.get("project") != project:
        return None, JsonResponse(
            {"error": _("No writable project is active.")}, status=403
        )
    groups = body.get("groups")
    if not isinstance(groups, list) or len([g for g in groups if g]) < 2:
        return None, JsonResponse(
            {"error": _("A report needs at least two groups of numbers.")}, status=400
        )
    if sum(len(g) for g in groups if isinstance(g, list)) > MAX_VALUES:
        return None, JsonResponse(
            {"error": _("Too many values for a report.")}, status=413
        )
    return body, None


def _build_pdf(body: Dict[str, Any]) -> Tuple[bytes, Dict[str, Any]]:
    from scitex_stats.reporting._pdf import report

    names = body.get("group_names")
    groups = body["groups"]
    data = dict(zip([str(n) for n in names], groups)) if isinstance(names, list) and len(names) == len(groups) else groups
    design = "within" if body.get("design") in ("within", "paired") else "between"
    posthoc = body.get("posthoc") if body.get("posthoc") in ("auto", "always", "never") else "auto"
    result = report(data, design, None, formats=("pdf",), posthoc=posthoc,
                    title=str(body.get("title") or "Statistical report")[:120],
                    y_label=str(body.get("y_label") or "Value")[:80])
    return result["pdf_bytes"], result["summary"]


def _filename() -> str:
    return f"stats-report_{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H%M%S')}.pdf"


@require_GET
def report_capabilities(request):
    from . import _projects

    authed = bool(getattr(getattr(request, "user", None), "is_authenticated", False))
    project = (request.GET.get(_projects.PROJECT_QUERY_PARAM) or "").strip()
    quick = (
        request.GET.get(_projects.QUICK_PARAM) or ""
    ).strip().lower() in _projects.TRUTHY
    pdf = _pdf_available()
    return JsonResponse(
        {
            "pdf": pdf,
            "save_to_files": files_saver() is not None and authed,
            "save_to_project": pdf
            and not quick
            and _projects.can_write(project, request),
        }
    )


@csrf_exempt  # stateless: builds a document from the posted numbers, stores nothing
@require_POST
def report_pdf(request):
    """The bundled report as a PDF download."""
    body, error = _payload(request)
    if error:
        return error
    try:
        data, summary = _build_pdf(body)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except RuntimeError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    response = HttpResponse(data, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{_filename()}"'
    response["X-Report-Primary-Test"] = summary["primary_test"]
    return response


@require_POST
def report_save(request):
    """Build the report and save it to the signed-in user's Files (Downloads)."""
    user = getattr(request, "user", None)
    if not getattr(user, "is_authenticated", False):
        return JsonResponse({"error": _("Sign in to save to Files.")}, status=401)
    save = files_saver()
    if save is None:
        return JsonResponse(
            {"error": _("Saving to Files is not available here.")}, status=501
        )
    body, error = _payload(request)
    if error:
        return error
    try:
        data, _summary = _build_pdf(body)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except RuntimeError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    return _save_to_files(user, save, _filename(), data)


@require_POST
def report_project_save(request):
    """Build and save the report in the active writable project."""
    from . import _projects, _report_reference

    project = _projects.current_project_id(request)
    if not _projects.can_write(project, request):
        return JsonResponse({"error": _("No writable project is active.")}, status=403)
    body, error = _payload(request, project=project)
    if error:
        return error
    try:
        data, summary = _build_pdf(body)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except RuntimeError as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    saved = _projects.save_report(project, data, request)
    if saved is None:
        return JsonResponse(
            {"error": _("Could not save the project report.")}, status=403
        )
    return JsonResponse(
        {
            **saved,
            "primary_test": summary["primary_test"],
            "primary_provenance": summary["primary_provenance"],
            "report_ref": _report_reference.issue(project, saved["path"], data, summary),
        },
        status=201,
    )


def _save_to_files(user, save: Callable, filename: str, data: bytes) -> JsonResponse:
    """Deliver already-built report bytes through the configured host service."""
    saved = save(user, filename, data)
    user_root = _import(getattr(settings, "SCITEX_APP_FILES_USER_ROOT", None))
    try:
        rel = saved.relative_to(user_root(user)).as_posix() if user_root else saved.name
    except (ValueError, AttributeError):
        rel = getattr(saved, "name", str(saved))
    return JsonResponse({"saved": rel, "files_url": getattr(settings, "SCITEX_APP_FILES_URL", "") or ""})


# EOF
