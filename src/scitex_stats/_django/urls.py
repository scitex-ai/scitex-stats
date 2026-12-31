#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""URL patterns for the scitex-stats Django app.

The hub mounts this module under its own prefix (e.g. ``/apps/u/stats/``);
standalone uses ``_standalone_urls`` which includes this one. ``app_name``
is set so namespace-relative reverse() works from a host urlconf.
"""

# PS-233: `django` and `scitex-sdk UI` are `[server]`-only distributions. This
# module is a Django URLconf — it has no meaning without them — so the
# guards FAIL LOUDLY with the extra to install instead of silently degrading.
try:
    from django.urls import path
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django.urls needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

try:
    from scitex_sdk.ui.project_scope import project_listing_view
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django.urls needs scitex-sdk UI, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

from . import (
    _compute_again_view,
    _long_table_view,
    _plot_views,
    _projects,
    _report_views,
    views,
)

app_name = "stats"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/health", views.health, name="health"),
    # The picker's HTTP contract: GET {projects, current}, POST {id} (403 when
    # the project is not accessible). The provider is the host's when one is
    # registered, else the standalone local-folder one (settings-driven).
    path(
        "api/project-scope",
        project_listing_view(_projects.provider),
        name="api_project_scope",
    ),
    # Project-default mode: list the active project's data, import one file,
    # and write artifacts back into the project.
    path("api/project-files", views.project_files, name="project_files"),
    path("api/project-import", views.project_import, name="project_import"),
    path("api/project-save", views.project_save, name="project_save"),
    path("api/compute-again", _compute_again_view.results_to_compute_again, name="results_to_compute_again"),
    # Calculations (tests, run, recommend, describe, effect sizes, power,
    # post-hoc, correction) are served at /api/v1/stats/ (scitex_stats._rest,
    # API contract v1 migration rows #59-#65, #110-#116); the page calls them
    # there. run-all stays here until the hub job store exists (row #111,
    # card hub-api-async-job-store-20261129).
    path("api/split-groups", _long_table_view.split_groups_view, name="split_groups"),
    path("api/run-all", views.run_all, name="run_all"),
    path("api/methods-text", views.methods_text, name="methods_text"),
    path("api/plot", _plot_views.plot, name="plot"),
    path("api/integrations", _plot_views.integrations, name="integrations"),
    path(
        "api/report/capabilities",
        _report_views.report_capabilities,
        name="report_capabilities",
    ),
    path("api/report/pdf", _report_views.report_pdf, name="report_pdf"),
    path("api/report/save", _report_views.report_save, name="report_save"),
    path(
        "api/report/project-save",
        _report_views.report_project_save,
        name="report_project_save",
    ),
]

# EOF
