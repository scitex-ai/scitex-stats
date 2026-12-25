#!/usr/bin/env python3
# File: src/scitex_stats/_bundle_io.py
"""scitex_stats ↔ SciTeX bundle I/O.

Convert ``run_test``-shaped result dicts into the canonical
``scitex_stats._dataclasses.Stats`` schema, and persist / load them as
SciTeX bundles (``kind="stats"``) via :mod:`scitex_io.bundle`.

``scitex-io`` is an OPTIONAL dependency (extra ``[bundle]``). This module
imports cleanly without it; the three public functions raise a clear
``ImportError`` when called in an environment that lacks ``scitex-io``::

    pip install scitex-stats[bundle]   # or: uv pip install 'scitex-stats[bundle]'

The statistical dataclasses (``Stats``, ``Analysis``, ``StatMethod``,
``StatResult``, ``EffectSize``) live here in ``scitex_stats`` as the single
source of truth; ``scitex_io.bundle`` imports them from this package. Hence
``test_result_to_stats`` only needs scitex-io for API consistency with the
bundle round-trip, not for the conversion itself.
"""

from __future__ import annotations

import math
import uuid
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

# ---------------------------------------------------------------------------
# Optional scitex-io.bundle import. The Bundle class is the only piece that
# genuinely requires scitex-io; the Stats schema itself is local (below).
# ---------------------------------------------------------------------------
try:
    from scitex_io.bundle import Bundle as _Bundle  # type: ignore[import-not-found]

    BUNDLE_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised via sys.modules shim test
    _Bundle = None  # type: ignore[assignment]
    BUNDLE_AVAILABLE = False

_MISSING_MSG = (
    "scitex-io is required for stats bundle I/O; install scitex-stats[bundle]"
)


def _require_bundle() -> None:
    if not BUNDLE_AVAILABLE:
        raise ImportError(_MISSING_MSG)


def _number(value: Any) -> Optional[float]:
    """*value* when it is a finite number, else ``None``: nothing is made up for it."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _verdict(values: Dict[str, Any], p_shown: Optional[float], alpha: float):
    """The test's own verdict, else the one of the p-value that counts; ``None`` without either."""
    for key in ("rejected", "significant"):
        verdict = values.get(key)
        if verdict is not None and verdict == verdict:  # NaN: a table without a verdict here
            return bool(verdict)
    return None if p_shown is None else p_shown < alpha


def _made_up(results: Dict[str, Any]) -> bool:
    """Whether these look like the numbers older versions wrote for a result they could not read."""
    return (
        results.get("p_value") == 1.0
        and results.get("statistic") == 0.0
        and not results.get("statistic_name")
    )


def _flat_effect_size(result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The effect size of a flat result, with its interval; ``None`` when it has none."""
    if result.get("effect_size") is None:
        return None
    ci = list(result.get("ci95") or ())
    return {
        "name": result.get("effect_size_metric", "d"),
        "value": result["effect_size"],
        "ci_lower": ci[0] if ci else result.get("effect_size_ci_lower"),
        "ci_upper": ci[1] if len(ci) > 1 else result.get("effect_size_ci_upper"),
        "ci_level": 0.95 if ci else result.get("ci_level", 0.95),
    }


def test_result_to_stats(result: Dict[str, Any]):
    """Convert a test-result dict to the canonical ``Stats`` schema.

    Parameters
    ----------
    result : dict
        Test result dictionary. Supports both formats:

        Legacy flat format::

            {"name": "Control vs Treatment", "method": "t-test",
             "p_value": 0.003, "effect_size": 1.21, "ci95": [0.5, 1.8]}

        The result of a test of this package is flat too, with its own names
        (``test_method``, ``pvalue``, ``stat_symbol``, ``effect_size_metric``;
        after a correction also ``pvalue_adjusted`` and ``rejected``).

        Nested format::

            {"method": {"name": "t-test", "variant": "independent"},
             "results": {"statistic": 2.5, "statistic_name": "t",
                         "p_value": 0.01}}

    Returns
    -------
    Stats
        Stats object suitable for bundle storage.
        A value the result does not have stays ``None``. ``significant`` follows
        the corrected p-value when there is one.

    Raises
    ------
    ImportError
        If scitex-io is not installed.
    """
    _require_bundle()

    from scitex_stats._dataclasses import (
        Analysis,
        EffectSize,
        StatMethod,
        StatResult,
        Stats,
    )

    method_data = result.get("method", result.get("test_method"))
    nested = isinstance(method_data, dict) or "results" in result
    if nested:
        method_data = method_data or {}
        if isinstance(method_data, str):
            method_data = {"name": method_data}
        method = StatMethod(
            name=method_data.get("name", "unknown"),
            variant=method_data.get("variant"),
            parameters=method_data.get("parameters", {}),
        )
        values = result.get("results", {})
        es = values.get("effect_size")
        if es is not None and not isinstance(es, dict):
            es = _flat_effect_size(values)
    else:
        method = StatMethod(name=method_data or "unknown", variant=None, parameters={})
        values = result
        es = _flat_effect_size(result)

    p_value = _number(values.get("p_value", values.get("pvalue")))
    adjusted = _number(values.get("pvalue_adjusted"))
    alpha = values.get("alpha", 0.05)
    stat_result = StatResult(
        statistic=_number(values.get("statistic")),
        statistic_name=values.get("statistic_name", values.get("stat_symbol", "")),
        p_value=p_value,
        df=values.get("df"),
        effect_size=EffectSize(
            name=es.get("name", ""),
            value=_number(es.get("value")),
            ci_lower=es.get("ci_lower"),
            ci_upper=es.get("ci_upper"),
            ci_level=es.get("ci_level", 0.95),
        )
        if es
        else None,
        significant=_verdict(values, p_value if adjusted is None else adjusted, alpha),
        alpha=alpha,
        pvalue_adjusted=adjusted,
        correction_method=values.get("correction_method"),
    )
    analysis_name = result.get("name", "analysis" if nested else "comparison")

    inputs = dict(result.get("inputs", {}))
    inputs["comparison_name"] = analysis_name
    analysis = Analysis(
        result_id=str(uuid.uuid4()),
        method=method,
        results=stat_result,
        inputs=inputs,
    )

    return Stats(analyses=[analysis])


def save_stats(
    comparisons: Union[List[Dict[str, Any]], Any],
    path: Union[str, Path],
    metadata: Optional[Dict[str, Any]] = None,
    as_zip: bool = False,
) -> Path:
    """Save statistical results as a SciTeX bundle (``kind="stats"``).

    Parameters
    ----------
    comparisons : list of dict, or Stats
        List of comparison-result dicts (each converted via
        :func:`test_result_to_stats`), or an already-built ``Stats`` object.
    path : str or Path
        Output bundle path (directory, or ``.zip`` when ``as_zip``).
    metadata : dict, optional
        Currently unused placeholder kept for API stability.
    as_zip : bool, optional
        If True, save as a ZIP archive (``.zip`` suffix enforced).

    Returns
    -------
    Path
        Path to the saved bundle.

    Raises
    ------
    ImportError
        If scitex-io is not installed.
    """
    _require_bundle()

    from scitex_stats._dataclasses import Stats

    p = Path(path)
    if as_zip and p.suffix != ".zip":
        p = p.with_suffix(".zip")

    bundle = _Bundle(p, create=True, kind="stats")

    if comparisons:
        if isinstance(comparisons, list) and isinstance(comparisons[0], dict):
            stats = Stats(analyses=[])
            for comp in comparisons:
                analysis_stats = test_result_to_stats(comp)
                stats.analyses.extend(analysis_stats.analyses)
            bundle.stats = stats
        else:
            bundle.stats = comparisons

    # Stats bundles carry no renderable figure; validation reads payload from
    # disk before save writes it, so skip both render and validate here.
    bundle.save(validate=False, render=False)
    return p


def _analyses(bundle) -> list:
    return list(bundle.stats.analyses) if bundle.stats and bundle.stats.analyses else []


def load_stats(path: Union[str, Path]) -> Dict[str, Any]:
    """Load a stats bundle into a flat, plot-friendly dict.

    Parameters
    ----------
    path : str or Path
        Path to the bundle.

    Returns
    -------
    dict
        ``{"comparisons": [...], "metadata": {...}}`` where each comparison
        is a flat dict (name, method, p_value, pvalue_adjusted, significant,
        effect_size, ci95, formatted). ``formatted`` holds the stars of the
        corrected p-value when there is one. What was not stored is ``None``.

    Warns
    -----
    UserWarning
        When a stored result looks like one that versions up to 1.5.3 wrote
        with made-up numbers (p = 1.0, statistic 0, no name of the statistic).

    Raises
    ------
    ImportError
        If scitex-io is not installed.
    """
    from scitex_stats._utils._formatters import p2stars

    _require_bundle()

    bundle = _Bundle(path)

    comparisons: List[Dict[str, Any]] = []
    if analyses := _analyses(bundle):
        for analysis in analyses:
            ad = analysis.to_dict()
            results = ad.get("results", {})
            p_val = results.get("p_value")
            adjusted = results.get("pvalue_adjusted")
            es_data = results.get("effect_size") or {}
            ci = [es_data.get("ci_lower"), es_data.get("ci_upper")]
            ci = [v for v in ci if v is not None]

            shown = p_val if adjusted is None else adjusted
            formatted = "" if shown is None else p2stars(shown)

            comparisons.append(
                {
                    "name": ad.get("inputs", {}).get("comparison_name", "comparison"),
                    "method": ad.get("method", {}).get("name", "unknown"),
                    "p_value": p_val,
                    "pvalue_adjusted": adjusted,
                    "significant": results.get("significant"),
                    "effect_size": es_data.get("value"),
                    "ci95": ci,
                    "formatted": formatted,
                }
            )

    doubtful = sum(_made_up(a.to_dict().get("results", {})) for a in _analyses(bundle))
    if doubtful:
        warnings.warn(
            f"{path}: {doubtful} of {len(comparisons)} results have p = 1.0, statistic 0 and "
            "no name of the statistic. scitex-stats up to 1.5.3 wrote this for results it could "
            "not read. Do not use these numbers; save the results again.",
            UserWarning,
            stacklevel=2,
        )

    return {
        "comparisons": comparisons,
        "metadata": bundle.spec.to_dict() if bundle.spec else {},
    }


__all__ = [
    "BUNDLE_AVAILABLE",
    "test_result_to_stats",
    "save_stats",
    "load_stats",
]

# EOF
