#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""``api/split-groups``: the groups of a long table (one row for each value).

The page sends two columns of a table as they stand in the file: the one with the
values and the one that names the group. The package's own ``resolve_groups`` splits
them; this view only says, by name, which rows gave no value.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

# PS-233: `django` is a `[server]`-only distribution. This module is a Django
# view — it has no meaning without the framework — so the guard FAILS LOUDLY
# with the extra to install instead of silently degrading.
try:
    from django.http import JsonResponse
    from django.views.decorators.csrf import csrf_exempt
    from django.views.decorators.http import require_POST
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django._long_table_view needs Django, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

#: Rows of one table (the browser reads the file; this bounds the request).
MAX_ROWS = 200_000

NO_VALUE, NOT_A_NUMBER, NO_GROUP = "no-value", "not-a-number", "no-group"


def _cells(column: List[Any]) -> List[str]:
    return ["" if cell is None else str(cell).strip() for cell in column]


def split_groups(values: List[Any], labels: List[Any]) -> Dict[str, Any]:
    """The groups that *labels* name, with their numbers, and the rows left out.

    ``groups`` holds ``{name, values}`` in the package's order (by name);
    ``left_out`` one ``{row, reason}`` for every row without a usable value or
    without a group (``row`` counts from 0).
    """
    import numpy as np
    import pandas as pd

    from scitex_stats._utils._csv_support import resolve_groups

    values, labels = _cells(values), _cells(labels)
    if len(values) != len(labels):
        raise ValueError("values and groups must have the same number of rows")
    numbers = pd.to_numeric(pd.Series(values, dtype="object"), errors="coerce")
    numbers = numbers.astype(float).replace([np.inf, -np.inf], np.nan)
    frame = pd.DataFrame(
        {"value": numbers, "group": [label or None for label in labels]}
    )
    groups, names = resolve_groups(frame, value_col="value", group_col="group", need_two=False)
    left_out = []
    for row, (cell, label, number) in enumerate(zip(values, labels, numbers)):
        if not cell:
            left_out.append({"row": row, "reason": NO_VALUE})
        elif number != number:  # NaN: something stands there, and it is no number
            left_out.append({"row": row, "reason": NOT_A_NUMBER})
        elif not str(label or "").strip():
            left_out.append({"row": row, "reason": NO_GROUP})
    return {
        "groups": [
            {"name": name, "values": [float(v) for v in group]}
            for name, group in zip(names, groups)
        ],
        "left_out": left_out,
    }


@csrf_exempt  # stateless: splits the posted columns, stores nothing
@require_POST
def split_groups_view(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "invalid JSON body"}, status=400)
    values = body.get("values") if isinstance(body, dict) else None
    labels = body.get("groups") if isinstance(body, dict) else None
    if not isinstance(values, list) or not isinstance(labels, list):
        return JsonResponse({"error": "values and groups must be arrays"}, status=400)
    if len(values) > MAX_ROWS:
        return JsonResponse({"error": f"at most {MAX_ROWS} rows"}, status=413)
    try:
        return JsonResponse(split_groups(values, labels))
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


__all__ = ["MAX_ROWS", "split_groups", "split_groups_view"]

# EOF
