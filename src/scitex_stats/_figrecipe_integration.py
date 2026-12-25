#!/usr/bin/env python3
# Timestamp: "2026-01-12 (ywatanabe)"
# File: scitex_stats/_figrecipe_integration.py
"""Figrecipe integration for statistical annotations on plots."""

from typing import Any, Dict, List, Optional, Union

import pandas as pd
from pandas.api.types import is_scalar
from scitex_dev import try_import_optional

# figrecipe is an optional [all]-tier dep; its _integrations submodule is not
# yet in the public API, so a missing module OR attr means "unavailable".
_fr_load_bundle = try_import_optional(
    "figrecipe._integrations._scitex_stats",
    attr="load_stats_bundle",
    extra="all",
    pkg="scitex-stats",
)
_fr_annotate = try_import_optional(
    "figrecipe.utils", attr="annotate_from_stats", extra="all", pkg="scitex-stats"
)
_fr_convert = try_import_optional(
    "figrecipe.utils", attr="from_scitex_stats", extra="all", pkg="scitex-stats"
)
_AVAILABLE = all(x is not None for x in (_fr_load_bundle, _fr_annotate, _fr_convert))


#: The keys that name the two groups of a pair, by function.
_PAIR_KEYS = (
    ("group1", "group2"),
    ("group", "vs_control"),
    ("group_i", "group_j"),
    ("treatment", "control"),
    ("var_x", "var_y"),
)


def _rows(results) -> List[Dict[str, Any]]:
    """The results one by one; a DataFrame, as the corrections return it, has one per row."""
    if isinstance(results, pd.DataFrame):
        # an empty cell is a value that row does not have
        return [
            {key: value for key, value in row.items() if not (is_scalar(value) and pd.isna(value))}
            for row in results.to_dict("records")
        ]
    return list(results)


def _with_shown_p(result: Dict[str, Any]) -> Dict[str, Any]:
    """*result* with the p a reader is shown, its stars and the names of its pair.

    figrecipe prints ``p_value`` and ``stars`` and finds a pair by ``"A vs B"``.
    """
    from ._utils._apa import shown_p
    from ._utils._apa._numbers import is_num
    from ._utils._formatters import p2stars
    from .correct._adjust import settled

    out = dict(result)
    if "comparisons" in result:
        out["comparisons"] = [_with_shown_p(row) for row in _rows(result["comparisons"])]
        return out
    p = shown_p(result)
    if is_num(p.value):
        out["p_value"] = p.value
        out.setdefault("stars", result.get("pstars") or p2stars(settled(p.value)))
    else:  # its stars are the text "NaN", which would be drawn
        out.pop("stars", None)
        out.pop("pstars", None)
    for first, second in _PAIR_KEYS:
        if first in result and second in result:
            out.setdefault("name", f"{result[first]} vs {result[second]}")
    return out


def to_figrecipe(
    stats_result: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
) -> Dict[str, Any]:
    """Convert scitex.stats result(s) to figrecipe format.

    Parameters
    ----------
    stats_result : dict, list of dict, or DataFrame
        Statistical result(s) from scitex.stats functions. Of a post-hoc
        result every pair is converted.

    Returns
    -------
    dict
        Figrecipe-compatible format with 'comparisons' list.
    """
    if not _AVAILABLE:
        raise ImportError("figrecipe >= 0.58.0 required: pip install 'scitex-stats[figrecipe]'")
    if isinstance(stats_result, dict):
        stats_result = stats_result.get("comparisons", [stats_result])
    return _fr_convert([_with_shown_p(r) for r in _rows(stats_result)])


def annotate(
    ax,
    stats: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    positions: Optional[Dict[str, float]] = None,
    style: str = "stars",
    **kwargs,
) -> List[Any]:
    """Add statistical annotations to a plot.

    Parameters
    ----------
    ax : axes of FigRecipe, or AxisWrapper
        The axes to annotate, from ``figrecipe.subplots()``. Axes of plain
        matplotlib raise ``TypeError``.
    stats : dict, list of dict, or DataFrame
        Statistical results (auto-converted if needed).
    positions : dict, optional
        Group name to x position mapping.
    style : str
        'stars', 'p_value', or 'both'.

    Returns
    -------
    list
        Created matplotlib artist objects.
    """
    if not _AVAILABLE:
        raise ImportError("figrecipe >= 0.58.0 required: pip install 'scitex-stats[figrecipe]'")

    # Convert if needed
    if isinstance(stats, (list, pd.DataFrame)) or "comparisons" not in stats:
        stats = to_figrecipe(stats)
    else:
        stats = _with_shown_p(stats)

    # Unwrap scitex.plt.AxisWrapper to its inner figrecipe RecordingAxes,
    # which is what `annotate_from_stats` needs (it calls
    # `add_stat_annotation`, defined on RecordingAxes, not raw mpl.Axes).
    # If `ax` is already a RecordingAxes, pass it straight through —
    # `_ax` would unwrap one level too far and land on raw matplotlib.
    fr_ax = getattr(ax, "_axis_mpl", ax)
    if not hasattr(fr_ax, "add_stat_annotation"):
        raise TypeError(
            "annotate needs axes of FigRecipe (fig, ax = figrecipe.subplots()), "
            f"got {type(ax).__module__}.{type(ax).__name__}"
        )

    return _fr_annotate(fr_ax, stats, positions=positions, style=style, **kwargs)


def load_and_annotate(
    ax,
    path: str,
    positions: Optional[Dict[str, float]] = None,
    style: str = "stars",
    **kwargs,
) -> List[Any]:
    """Load stats from bundle file and annotate plot.

    Parameters
    ----------
    ax : Axes or AxisWrapper
        The axes to annotate.
    path : str
        Path to .statsz or .zip bundle.
    positions : dict, optional
        Group name to x position mapping.
    style : str
        'stars', 'p_value', or 'both'.

    Returns
    -------
    list
        Created matplotlib artist objects.
    """
    if not _AVAILABLE:
        raise ImportError("figrecipe >= 0.58.0 required: pip install 'scitex-stats[figrecipe]'")

    fr_stats = _fr_load_bundle(path)
    return annotate(ax, fr_stats, positions=positions, style=style, **kwargs)


__all__ = ["to_figrecipe", "annotate", "load_and_annotate"]

# EOF
