#!/usr/bin/env python3
# File: src/scitex_stats/_django/_compute_again_view.py

"""``api/compute-again``: saved results of the project that have to be computed again.

Read only. The files are those the page itself saved (``stats/results/*.json``),
under the same access rules as every other project file (:mod:`._projects`).
"""

from __future__ import annotations

import json

# PS-233: `django` is a `[server]`-only distribution. This module is a Django
# view — it has no meaning without the framework — so the guard FAILS LOUDLY
# with the extra to install instead of silently degrading.
try:
    from django.http import JsonResponse
    from django.views.decorators.http import require_GET
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django._compute_again_view needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

from .._compute_again import compared_groups, compute_again, figure_may_be_old
from ._figure_version import version_of


@require_GET
def results_to_compute_again(request):
    from . import _projects

    found = []
    pairs = False
    active = _projects.current_project_id(request)
    for name, text in _projects.saved_results(active, request):
        try:
            result = json.loads(text)
            again = compute_again(result)
            pairs = pairs or compared_groups(result)
        except (ValueError, RecursionError):
            continue  # not a result of this package
        if again is not None:
            found.append({"name": name, **again})
    pairs = pairs or any(
        figure_may_be_old(version_of(start))
        for _name, start in _projects.saved_figures(active, request)
    )
    return JsonResponse({"results": found, "pairs": pairs})


__all__ = ["results_to_compute_again"]

# EOF
