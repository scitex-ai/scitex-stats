#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Views for the scitex-stats Django app (the Statistics calculator UI).

Every view is a thin adapter over the ``scitex_stats`` package — no
statistical logic lives here. The dispatcher, effect sizes, power,
post-hoc, and corrections are all imported from the common package (the
whole point of compass §12 L451/#210: logic in the package, thin app UI).
"""

from __future__ import annotations

from typing import Any, Dict, List

# PS-233: `django` and `scitex-sdk` are `[server]`-only distributions. This
# module is a Django view set — it has no meaning without them — so the
# guards FAIL LOUDLY with the extra to install instead of silently degrading.
try:
    from django.apps import apps as _django_apps
    from django.core.exceptions import ImproperlyConfigured
    from django.http import HttpResponse, JsonResponse
    from django.template.loader import render_to_string
    from django.views.decorators.csrf import csrf_exempt
    from django.views.decorators.http import require_GET, require_POST
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django.views needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

try:
    from scitex_sdk.app.embed import mount_prefix
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django.views needs scitex-sdk, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

# The dotted INSTALLED_APPS entry a host must carry for these views to work
# (one string, so the refusal and the docs name the same thing — see apps.py
# for why the label is "stats_calculator").
APP_NAME = "scitex_stats._django"
APP_CONFIG_PATH = "scitex_stats._django.apps.StatsCalculatorConfig"
APP_LABEL = "stats_calculator"


def _refuse_unless_app_installed() -> None:
    """Fail at import when a host serves these views without our app.

    The hub mounts this module's views under its own urlconf. If the host
    forgets to add ``StatsCalculatorConfig`` to INSTALLED_APPS, Django's
    app_directories template loader never sees ``stats/stats.html`` and
    every request to the app answers 500 TemplateDoesNotExist. Serving an
    app's views without installing the app is a declaration the host cannot
    honour, so it must fail where the cause is legible — at import time,
    which is where ``manage.py check`` and the host's urlconf both reach.

    Three-valued on purpose: the app registry may not be READY when a script
    or doc build imports this module early. That is UNKNOWN, not
    "installed", and an import-time guard must not raise on unknown.
    """
    if not _django_apps.ready:
        return
    if _django_apps.is_installed(APP_NAME):
        return
    raise ImproperlyConfigured(
        f"{__name__} was imported, but '{APP_NAME}' is not in INSTALLED_APPS. "
        "Django's template loader only searches installed apps, so every page "
        "view here would answer 500 TemplateDoesNotExist (stats/stats.html). "
        f"Add '{APP_CONFIG_PATH}' (label '{APP_LABEL}') to the host project's "
        "INSTALLED_APPS next to the other mounted leaf apps."
    )


_refuse_unless_app_installed()

# Stats fills only the module pane; the shell's AI/files/viewer panes stay closed.
SHELL_PANES = {"ai": "unused", "files": "unused", "viewer": "unused"}


def _safe(payload: Any) -> Any:
    """JSON-safe conversion (numpy -> native, NaN/Inf -> null)."""
    from scitex_stats._utils._serialize import finite_json_values

    try:
        from scitex_stats import to_json_safe

        payload = to_json_safe(payload)
    except Exception:
        pass
    return finite_json_values(payload)


def index(request):
    """Serve the Statistics page (Data | Test | Results panes)."""
    # PS-233: `scitex-sdk UI` is `[server]`-only; guarded (unreachable when it is
    # absent — the module import already raised — but the guard is the contract).
    try:
        from scitex_sdk.ui.branding import shell_context
    except ImportError as exc:
        raise ImportError(
            "scitex_stats._django.views.index needs scitex-sdk UI, which is not installed. "
            "Install the optional stack: pip install 'scitex-stats[server]'"
        ) from exc

    from scitex_stats import __version__

    from . import _projects

    context = shell_context("Stats", panes=SHELL_PANES)
    context["stx_mount"] = mount_prefix(request)
    # App-header identity: OUR package version (never the host's) and the
    # project this request resolves to, so the shared picker renders the
    # current one instead of guessing.
    context["stats_version"] = __version__
    # NAMESPACED on purpose: the Hub's global template uses `current_project` for its
    # own Project MODEL (its tree preseed calls `.pk` on it). Exporting our id under
    # that name shadowed the model with a string and 500-ed every mounted request.
    context["stats_current_project_id"] = _projects.current_project_id(request)
    # Project-default mode renders the active project's AUTHORIZED files. An
    # unauthorized/absent project yields [] here and the panel stays hidden,
    # so the page never hints at data the caller cannot read.
    context["project_files"] = (
        _projects.list_data_files(context["stats_current_project_id"], request) or []
    )
    html = render_to_string("stats/stats.html", context, request=request)
    return HttpResponse(html)


@require_GET
def health(request):
    """Liveness probe; also proves the package is importable end-to-end."""
    from scitex_stats import __version__

    return JsonResponse(
        _safe(
            {
                "status": "ok",
                "app": "scitex-stats",
                "package_version": __version__,
                "tests": len(_available_tests()),
            }
        )
    )


def _available_tests() -> List[str]:
    from scitex_stats import available_tests

    return list(available_tests())


def _recommend_args(body: Dict[str, Any]) -> Dict[str, Any]:
    groups = body.get("groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError("groups required")
    names = body.get("group_names")
    return {
        "data": groups,
        "design": body.get("design") or None,
        "scale": body.get("scale") or None,
        "group_names": [str(n) for n in names] if isinstance(names, list) else None,
    }


@csrf_exempt
@require_POST
def run_all(request):
    """Every applicable test in sequence: primary + labelled sensitivity analyses."""
    import json

    from scitex_stats import run_all_applicable

    body = _parse_body(request, json)
    if isinstance(body, dict) and "error" in body:
        return JsonResponse(body, status=body.pop("status", 400))
    try:
        out = run_all_applicable(
            **_recommend_args(body),
            primary=body.get("primary") or None,
            alternative=body.get("alternative", "two-sided"),
            assume_equal_variance=bool(body.get("assume_equal_variance")),
        )
    except (TypeError, ValueError) as e:
        return JsonResponse({"error": str(e)}, status=400)
    out.pop("recommendation", None)  # the page already holds it
    return JsonResponse(_safe(out))


@csrf_exempt
@require_POST
def methods_text(request):
    """Paste-ready methods paragraph for the current analysis (page text).

    Body: primary (test id), design (between|within), alpha, k (groups or
    conditions), rationale_short, optional alternative, manual_selection,
    posthoc {method, forced} and
    sensitivity [test ids]. Same text ``build_report`` prints, served so the
    page and the PDF cannot drift.
    """
    import json

    from scitex_stats.reporting._pdf._methods import methods_text as _text

    body = _parse_body(request, json)
    if isinstance(body, dict) and "error" in body:
        return JsonResponse(body, status=body.pop("status", 400))
    posthoc = body.get("posthoc")
    if posthoc is not None and (
        not isinstance(posthoc, dict) or "method" not in posthoc
    ):
        return JsonResponse({"error": "posthoc must be {method, forced}"}, status=400)
    sensitivity = body.get("sensitivity") or []
    if not isinstance(sensitivity, list) or any(
        not isinstance(t, str) for t in sensitivity
    ):
        return JsonResponse(
            {"error": "sensitivity must be an array of test ids"}, status=400
        )
    try:
        out = _text(
            primary=body.get("primary"),
            design=body.get("design"),
            alpha=body.get("alpha", 0.05),
            k=body.get("k"),
            rationale_short=body.get("rationale_short", ""),
            posthoc=posthoc,
            sensitivity=sensitivity,
            alternative=body.get("alternative", "two-sided"),
            manual_selection=body.get("manual_selection", False),
        )
    except (TypeError, ValueError) as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse(_safe(out))


def _parse_body(request, json):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return {"error": "invalid JSON body", "status": 400}


# ---------------------------------------------------------------------------
# Project-default mode: the active project's data, and the artifacts written
# back to it. Every route is fail-closed through _projects (an unauthorized
# project id has no path at all), so a host that mounts this app behind its
# own auth still cannot read a project the provider does not list for the
# caller.
# ---------------------------------------------------------------------------


@require_GET
def project_files(request):
    """List the ACTIVE project's authorized CSV/TSV files."""
    from . import _projects

    active = _projects.current_project_id(request)
    files = _projects.list_data_files(active, request)
    if files is None:
        return JsonResponse({"error": "project not accessible"}, status=403)
    return JsonResponse({"project": active, "files": files})


@require_GET
def project_import(request):
    """Read one authorized data file of the ACTIVE project."""
    from . import _projects

    active = _projects.current_project_id(request)
    name = request.GET.get("name", "")
    text = _projects.read_data_file(active, name, request)
    if text is None:
        # One refusal for every reason: no active project, unsafe name, wrong
        # format, symlink, missing, oversized. A caller learns only "not
        # available".
        return JsonResponse({"error": "file not available"}, status=403)
    return JsonResponse({"project": active, "name": name, "text": text})


@require_POST  # CSRF enforced: the page carries the token and the client sends it
def project_save(request):
    """Write an analysis, result, plot, config, or provenance file into the project."""
    import json

    from . import _projects

    body = _parse_body(request, json)
    if isinstance(body, dict) and "error" in body:
        return JsonResponse(body, status=body.pop("status", 400))
    active = _projects.current_project_id(request)
    # SERVER-SIDE BINDING: the artifact lands in the project THIS REQUEST
    # resolves, never in an id the client names. An absent active project is the
    # stateless Quick-analysis state, so every persistence attempt is refused —
    # Quick mode cannot write even if a caller forges the body.
    if not isinstance(body, dict):
        return JsonResponse({"error": "expected a JSON object"}, status=400)
    if not active or str(body.get("project") or "") != active:
        return JsonResponse({"error": "no active project"}, status=403)
    if body.get("kind") == "analysis":
        return _save_project_analysis(active, body.get("payload"), request)
    saved = _projects.save_artifact(
        active,
        body.get("kind"),
        body.get("name"),
        body.get("payload"),
        payload_base64=body.get("payload_base64"),
        request=request,
    )
    if saved is None:
        return JsonResponse({"error": "not saved"}, status=403)
    return JsonResponse(saved, status=201)


def _save_project_analysis(project, result, request):
    from .._bundle_io import _result_to_stats
    from . import _calculation_proof, _projects, _report_reference

    if not isinstance(result, dict) or not isinstance(result.get("test_method"), str):
        return JsonResponse({"error": "a calculator result is required"}, status=400)
    flat = {
        key: value
        for key, value in result.items()
        if key not in ("inputs", "method", "results")
    }
    try:
        stats = _result_to_stats(flat)
        primary = stats.analyses[0]
        has_proof = "calculation_proof" in flat
        if has_proof and not _calculation_proof.matches_calculation(
            project, primary, flat.pop("calculation_proof")
        ):
            return JsonResponse(
                {"error": "calculation proof does not match this result"}, status=400
            )
        primary.inputs["role"] = "primary"
        plot_path = _projects.saved_plot_path(project, result.get("plot_path"), request)
        if plot_path:
            primary.inputs["plot_path"] = plot_path
        report = _report_reference.verified_report(project, flat, request)
        if report:
            primary.inputs.update(report)
        if has_proof:
            _calculation_proof.attest_saved_primary(project, primary)
        rows = result.get("sensitivity_results", [])
        stats.analyses.extend(
            _project_sensitivity(rows, result.get("alternative") or "two-sided")
        )
        stats.analyses.extend(_project_posthoc(result.get("posthoc_results")))
    except (TypeError, ValueError, OverflowError):
        return JsonResponse({"error": "invalid calculator result"}, status=400)
    saved = _projects.save_artifact(
        project, "results", "analysis.json", stats.to_dict(), request=request
    )
    if saved is None:
        return JsonResponse({"error": "not saved"}, status=403)
    return JsonResponse({**saved, "analysis_id": primary.result_id}, status=201)


def _validate_comparison_summary(row):
    from math import isfinite

    for key in ("stat_symbol", "effect_size_metric"):
        if row.get(key) is not None and not isinstance(row[key], str):
            raise ValueError("invalid comparison label")
    df = row.get("df")
    values = df if isinstance(df, list) else [df]
    if any(
        value is not None and (type(value) not in (int, float) or not isfinite(value))
        for value in values
    ):
        raise ValueError("invalid comparison degrees of freedom")


def _project_sensitivity(rows, alternative):
    """Convert the completed comparison rows submitted with a primary result."""
    from .._bundle_io import _result_to_stats
    from .._recommend._applicability import SPECS

    if not isinstance(rows, list) or len(rows) > len(SPECS):
        raise ValueError("invalid sensitivity results")
    seen = set()
    fields = (
        "pvalue",
        "statistic",
        "stat_symbol",
        "df",
        "significant",
        "effect_size",
        "effect_size_metric",
        "provenance_ref",
    )
    for row in rows:
        test_id = row.get("test_id") if isinstance(row, dict) else None
        if not isinstance(test_id, str) or test_id not in SPECS or test_id in seen:
            raise ValueError("invalid sensitivity test")
        pvalue = row.get("pvalue")
        if type(pvalue) not in (int, float) or not 0 <= pvalue <= 1:
            raise ValueError("invalid sensitivity p-value")
        _validate_comparison_summary(row)
        seen.add(test_id)
        comparison = {key: row[key] for key in fields if key in row}
        comparison.update(test_method=SPECS[test_id].label, alternative=alternative)
        analysis = _result_to_stats(comparison).analyses[0]
        analysis.inputs.update(role="sensitivity", test_id=test_id)
        yield analysis


def _project_posthoc(snapshot):
    """Convert the automatic comparison summaries in a project snapshot."""
    from .._bundle_io import _result_to_stats
    from .._rest._catalog import MAX_AUTO_GROUPS
    from ..posthoc._auto import _CORRECTIONS, _LABELS

    if snapshot is None:
        return
    if not isinstance(snapshot, dict):
        raise ValueError("invalid post-hoc results")
    method, alpha, rows = (
        snapshot.get(key) for key in ("method", "alpha", "comparisons")
    )
    if not isinstance(method, str) or method not in _LABELS:
        raise ValueError("invalid post-hoc procedure")
    if type(alpha) not in (int, float) or not 0 < alpha < 1:
        raise ValueError("invalid post-hoc alpha")
    exploratory = snapshot.get("exploratory", False)
    if not isinstance(exploratory, bool):
        raise ValueError("invalid post-hoc inference status")
    max_pairs = MAX_AUTO_GROUPS * (MAX_AUTO_GROUPS - 1) // 2
    if not isinstance(rows, list) or len(rows) > max_pairs:
        raise ValueError("invalid post-hoc comparisons")
    seen = set()
    fields = (
        "statistic",
        "stat_symbol",
        "df",
        "effect_size",
        "effect_size_metric",
        "mean_diff",
        "mean_rank_diff",
    )
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid post-hoc comparison")
        groups = (row.get("group_i"), row.get("group_j"))
        if (
            any(not isinstance(name, str) or not name for name in groups)
            or groups[0] == groups[1]
        ):
            raise ValueError("invalid post-hoc comparison groups")
        pair = frozenset(groups)
        if pair in seen:
            raise ValueError("duplicate post-hoc group pair")
        seen.add(pair)
        adjusted, raw = row.get("p_adjusted"), row.get("p_unadjusted")
        for pvalue in (adjusted, raw) if raw is not None else (adjusted,):
            if type(pvalue) not in (int, float) or not 0 <= pvalue <= 1:
                raise ValueError("invalid post-hoc p-value")
        _validate_comparison_summary(row)
        comparison = {key: row[key] for key in fields if key in row}
        comparison.update(
            test_method=_LABELS[method],
            alternative="two-sided",
            group_i=groups[0],
            group_j=groups[1],
            alpha=alpha,
            p_value=raw,
            pvalue_adjusted=adjusted,
            correction_method=_CORRECTIONS[method],
        )
        analysis = _result_to_stats(comparison).analyses[0]
        analysis.inputs.update(role="posthoc", test_id=method, exploratory=exploratory)
        yield analysis


# EOF
