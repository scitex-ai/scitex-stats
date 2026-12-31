#!/usr/bin/env python3
# File: src/scitex_stats/_bundle_io.py
"""scitex_stats ↔ SciTeX bundle I/O.

Convert ``run_test``-shaped result dicts into the canonical
``scitex_stats._dataclasses.Stats`` schema, and persist / load them as
SciTeX bundles (``kind="stats"``) via :mod:`scitex_io.bundle`.

``scitex-io`` is an OPTIONAL dependency (extra ``[bundle]``). This module
imports cleanly without it, and standalone Stats JSON can be read without it.
Bundle operations require the extra::

    pip install scitex-stats[bundle]   # or: uv pip install 'scitex-stats[bundle]'

The statistical dataclasses (``Stats``, ``Analysis``, ``StatMethod``,
``StatResult``, ``EffectSize``) live here in ``scitex_stats`` as the single
source of truth; ``scitex_io.bundle`` imports them from this package. Hence
``test_result_to_stats`` only needs scitex-io for API consistency with the
bundle round-trip, not for the conversion itself.
"""

from __future__ import annotations

import json
import math
import re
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


def _receipt_fingerprints(receipt: Any) -> Dict[str, str]:
    """Copy only the identifiers used to link a saved result to its receipt."""
    if not isinstance(receipt, dict):
        return {}
    fingerprints = {}
    for key in ("input_sha256", "receipt_sha256", "result_sha256"):
        digest = receipt.get(key)
        if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest):
            fingerprints[key] = digest
    return fingerprints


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
        if (
            verdict is not None and verdict == verdict
        ):  # NaN: a table without a verdict here
            return bool(verdict)
    return None if p_shown is None else p_shown < alpha


# From this size on, the statistic gives a two-sided p below 1 whatever the sample size.
_NOT_P_ONE = {"t": 0.01, "r": 0.01, "F": 1.0}


def _made_up(analysis: Dict[str, Any]) -> bool:
    """Whether the p-value looks like the 1.0 older versions wrote when they could not read it."""
    results = analysis.get("results", {})
    statistic = _number(results.get("statistic"))
    if results.get("p_value") != 1.0 or statistic is None:
        return False
    name = results.get("statistic_name")
    if not name:  # they lost the name together with the p-value
        return True
    side = analysis.get("method", {}).get("parameters", {}).get("alternative")
    if side in (
        "less",
        "greater",
    ):  # p = 1.0 is right for a large difference to the other side
        return False
    return abs(statistic) >= _NOT_P_ONE.get(name, math.inf)


_STATISTICS = (("t_statistic", "t"), ("q_statistic", "q"), ("z_statistic", "z"))
_DF_PAIRS = (("df1", "df2"), ("df_between", "df_within"), ("df_effect", "df_error"))
# What a pair of a post-hoc test was subtracted from, and the result of it.
_DIFFERENCES = ("difference", "mean_diff", "mean_rank_diff")
_DIFFERENCE_INTERVAL = ("mean_diff_ci", "mean_diff_ci_level")
# The names under which the tests give their sample sizes.
_SAMPLE_SIZES = (
    "n",
    "n_x",
    "n_y",
    "n_pairs",
    "n_samples",
    "n_total",
    "n_i",
    "n_j",
    "n_treatment",
    "n_control",
)
_GROUP_PAIRS = (
    ("group_i", "group_j"),
    ("treatment", "control"),
    ("group1", "group2"),
    ("group", "vs_control"),
)


def _statistic(values: Dict[str, Any]):
    """The statistic and its name; a pair of a post-hoc test has both in one key."""
    if values.get("statistic") is None:
        for key, name in _STATISTICS:
            if values.get(key) is not None:
                return _number(values[key]), name
    return _number(values.get("statistic")), values.get(
        "statistic_name", values.get("stat_symbol", "")
    )


def _pair(values: Dict[str, Any], names) -> Optional[list]:
    """The two values under the first pair of *names* that is there."""
    for first, second in names:
        if values.get(first) is not None and values.get(second) is not None:
            return [values[first], values[second]]
    return None


def _sample_sizes(values: Dict[str, Any]) -> Dict[str, Any]:
    """The sample sizes of a result under the names the test gave them."""
    sizes = {}
    for key in _SAMPLE_SIZES:
        size = values.get(key)
        if isinstance(size, (list, tuple)):
            sizes[key] = [int(one) for one in size]
        elif _number(size) is not None:
            sizes[key] = int(size)
    return sizes


def _difference_interval(values: Dict[str, Any]) -> Dict[str, Any]:
    """The interval of a mean difference and its level; empty when there is none."""
    if values.get("mean_diff") is None:
        return {}
    interval = _pair(
        values, (("mean_diff_ci_lower", "mean_diff_ci_upper"), ("ci_lower", "ci_upper"))
    )
    if interval is None or not all(
        # a one-sided test has one open end, "-inf" or "inf"
        end in ("-inf", "inf") or _number(end) is not None
        for end in interval
    ):
        return {}
    level = values.get("ci_level")
    if level is None:
        level = round(1 - values.get("alpha", 0.05), 10)
    return {"mean_diff_ci": interval, "mean_diff_ci_level": level}


def _flat_effect_size(result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The effect size of a flat result, with its interval; ``None`` when it has none."""
    if result.get("effect_size") is None:
        return None
    ci = list(result.get("ci95") or ())
    if not ci and result["effect_size"] == result.get("statistic"):
        # a correlation is its own effect size: the interval of r is the one of both
        result = {
            "effect_size_ci_lower": result.get("ci_lower"),
            "effect_size_ci_upper": result.get("ci_upper"),
            **result,
        }
    return {
        "name": result.get("effect_size_metric", "d"),
        "value": result["effect_size"],
        "ci_lower": ci[0]
        if ci
        else result.get("effect_size_ci_lower", result.get("effect_ci_lower")),
        "ci_upper": ci[1]
        if len(ci) > 1
        else result.get("effect_size_ci_upper", result.get("effect_ci_upper")),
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
        the corrected p-value when there is one. A supplied comparison ID is
        preserved when re-exporting a loaded result.
        Receipt fingerprints are kept as a reference to the original result.

    Raises
    ------
    ImportError
        If scitex-io is not installed.
    """
    _require_bundle()
    return _result_to_stats(result)


def _result_to_stats(result: Dict[str, Any]):
    """Convert a result without opening a bundle or requiring scitex-io."""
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
        side = result.get("alternative")
        method = StatMethod(
            name=method_data or "unknown",
            variant=None,
            parameters={"alternative": side} if side else {},
        )
        values = result
        es = _flat_effect_size(result)

    p_value = _number(
        values.get("p_value", values.get("pvalue", values.get("p_unadjusted")))
    )
    adjusted = _number(values.get("pvalue_adjusted"))
    alpha = values.get("alpha", 0.05)
    statistic, statistic_name = _statistic(values)
    df1, df2 = _pair(values, _DF_PAIRS) or (None, None)
    stat_result = StatResult(
        statistic=statistic,
        statistic_name=statistic_name,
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
        df1=_number(df1),
        df2=_number(df2),
    )
    groups = _pair(result, _GROUP_PAIRS)
    inputs = dict(result.get("inputs", {}))
    nested_fingerprints = _receipt_fingerprints(inputs.pop("provenance_ref", None))
    fingerprints = (
        _receipt_fingerprints(result.get("provenance"))
        or _receipt_fingerprints(result.get("provenance_ref"))
        or nested_fingerprints
    )
    if fingerprints:
        inputs["provenance_ref"] = fingerprints
    analysis_name = result.get("name")
    if groups:
        inputs.setdefault("groups", [str(group) for group in groups])
        analysis_name = analysis_name or " vs ".join(inputs["groups"])
    for key in _DIFFERENCES:
        value = values.get(key)
        value = value if isinstance(value, str) else _number(value)
        if value is not None:
            inputs.setdefault(key, value)
    if sizes := _sample_sizes(values):
        inputs.setdefault("sample_sizes", sizes)
    for key, value in _difference_interval(values).items():
        inputs.setdefault(key, value)
    # Under these names it is always the first minus the second (posthoc_tukey, posthoc_dunnett ...).
    ordered = _pair(result, _GROUP_PAIRS[:2])
    if ordered and "mean_diff" in inputs:
        inputs.setdefault("difference", f"{ordered[0]} - {ordered[1]}")
    analysis_name = analysis_name or ("analysis" if nested else "comparison")

    inputs["comparison_name"] = analysis_name
    result_id = result.get("result_id")
    if not isinstance(result_id, str) or not result_id:
        result_id = str(uuid.uuid4())
    analysis = Analysis(
        result_id=result_id,
        method=method,
        results=stat_result,
        inputs=inputs,
    )

    return Stats(analyses=[analysis])


def _as_stats(comparisons: Any):
    """*comparisons* as a ``Stats`` object; what cannot be stored is refused."""
    from scitex_stats._dataclasses import Stats

    if isinstance(comparisons, Stats):
        return comparisons
    if isinstance(comparisons, dict) and "comparisons" not in comparisons:
        comparisons = [comparisons]
    if not isinstance(comparisons, (list, tuple)) or not all(
        isinstance(comparison, dict) for comparison in comparisons
    ):
        raise TypeError(
            "save_stats takes one result (a dict), a list of results, or a Stats object, "
            f"not {type(comparisons).__name__}. A table of results: "
            "table.to_dict('records'). What load_stats returned: its 'comparisons'."
        )
    stats = Stats(analyses=[])
    for comparison in comparisons:
        stats.analyses.extend(test_result_to_stats(comparison).analyses)
    return stats


def save_stats(
    comparisons: Union[Dict[str, Any], List[Dict[str, Any]], Any],
    path: Union[str, Path],
    metadata: Optional[Dict[str, Any]] = None,
    as_zip: bool = False,
) -> Path:
    """Save statistical results as a SciTeX bundle (``kind="stats"``).

    Parameters
    ----------
    comparisons : dict, list of dict, or Stats
        One result, or a list of results (each converted via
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
    TypeError
        If *comparisons* is something else. Nothing is written then.
    """
    _require_bundle()

    stats = None if comparisons is None else _as_stats(comparisons)

    p = Path(path)
    if as_zip and p.suffix != ".zip":
        p = p.with_suffix(".zip")

    bundle = _Bundle(p, create=True, kind="stats")

    if stats is not None and stats.analyses:
        bundle.stats = stats

    # Stats bundles carry no renderable figure; validation reads payload from
    # disk before save writes it, so skip both render and validate here.
    bundle.save(validate=False, render=False)
    return p


def _stored_stats(path: Path):
    if path.suffix.lower() == ".json" and not path.is_dir():
        from ._dataclasses import Stats

        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("analyses") if isinstance(data, dict) else None
        invalid = f"{path}: expected a Stats JSON object with valid analyses"
        if not isinstance(rows, list) or not all(
            isinstance(row, dict)
            and isinstance(row.get("method"), dict)
            and isinstance(row.get("results"), dict)
            and isinstance(row.get("inputs", {}), dict)
            for row in rows
        ):
            raise ValueError(invalid)
        try:
            return Stats.from_dict(data), {}
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(invalid) from exc

    _require_bundle()
    bundle = _Bundle(path)
    return bundle.stats, bundle.spec.to_dict() if bundle.spec else {}


def load_stats(path: Union[str, Path]) -> Dict[str, Any]:
    """Load a stats bundle or standalone project Stats JSON into a flat dict.

    Parameters
    ----------
    path : str or Path
        Path to the bundle archive, directory, or saved Stats JSON.

    Returns
    -------
    dict
        ``{"comparisons": [...], "metadata": {...}}`` where each comparison
        is a flat dict (result_id, provenance_ref, name, method, alternative, statistic,
        statistic_name, df, df1, df2,
        groups, sample_sizes, p_value, pvalue_adjusted, correction_method, difference,
        mean_diff, mean_diff_ci, mean_diff_ci_level, mean_rank_diff, significant,
        effect_size, effect_size_name, ci95, formatted). ``sample_sizes`` holds
        them under the names of the test (``{"n_x": 16, "n_y": 14}``). ``ci95`` is the interval of the effect size,
        ``mean_diff_ci`` the one of the mean difference, at the level beside it.
        ``formatted`` holds the stars of the corrected p-value when there is one.
        ``difference`` says what was subtracted from what, e.g. ``"B - A"``. ``df1`` and ``df2`` belong to an F test, ``groups`` to a
        pair of a post-hoc test. What was not stored is ``None``.
        ``provenance_ref`` holds only fingerprints of the source result and receipt.
        Saved roles and artifact references are included when present.
        Standalone JSON has no bundle metadata, so ``metadata`` is empty.

    Warns
    -----
    UserWarning
        When a stored result looks like one for which versions up to 1.5.3 made
        up p = 1.0: exactly 1.0 beside a statistic without a name, or beside a
        t, F or r that cannot give it.

    Raises
    ------
    ImportError
        If opening a bundle and scitex-io is not installed.
    """
    from scitex_stats._utils._formatters import p2stars

    stats, metadata = _stored_stats(Path(path))
    analyses = stats.analyses if stats and stats.analyses else []

    comparisons: List[Dict[str, Any]] = []
    if analyses:
        for analysis in analyses:
            ad = analysis.to_dict()
            results = ad.get("results", {})
            method = ad.get("method", {})
            inputs = ad.get("inputs", {})
            parameters = method.get("parameters")
            p_val = results.get("p_value")
            adjusted = results.get("pvalue_adjusted")
            es_data = results.get("effect_size") or {}
            ci = [es_data.get("ci_lower"), es_data.get("ci_upper")]
            ci = [v for v in ci if v is not None]

            shown = p_val if adjusted is None else adjusted
            formatted = "" if shown is None else p2stars(shown)

            comparisons.append(
                {
                    "result_id": ad.get("result_id") or None,
                    "provenance_ref": _receipt_fingerprints(
                        ad.get("inputs", {}).get("provenance_ref")
                    )
                    or None,
                    "name": ad.get("inputs", {}).get("comparison_name", "comparison"),
                    "method": method.get("name", "unknown"),
                    "alternative": parameters.get("alternative")
                    if isinstance(parameters, dict)
                    else None,
                    "statistic": results.get("statistic"),
                    "statistic_name": results.get("statistic_name") or None,
                    "df": results.get("df"),
                    "df1": results.get("df1"),
                    "df2": results.get("df2"),
                    "groups": ad.get("inputs", {}).get("groups"),
                    "sample_sizes": ad.get("inputs", {}).get("sample_sizes"),
                    "p_value": p_val,
                    "pvalue_adjusted": adjusted,
                    "correction_method": results.get("correction_method"),
                    **{
                        key: inputs.get(key)
                        for key in (*_DIFFERENCES, *_DIFFERENCE_INTERVAL)
                    },
                    **{
                        key: inputs[key]
                        for key in ("role", "plot_path", "report_path", "report_sha256")
                        if key in inputs
                    },
                    "significant": results.get("significant"),
                    "effect_size": es_data.get("value"),
                    "effect_size_name": es_data.get("name") or None,
                    "ci95": ci,
                    "formatted": formatted,
                }
            )

    doubtful = sum(_made_up(a.to_dict()) for a in analyses)
    if doubtful:
        warnings.warn(
            f"{path}: {doubtful} of {len(comparisons)} results have p = 1.0 beside a statistic "
            "that has no name or cannot give it. scitex-stats up to 1.5.3 wrote p = 1.0 for "
            "results it could not read. Do not use these numbers; save the results again. "
            "(The p-value of a one-sided test can be 1.0.)",
            UserWarning,
            stacklevel=2,
        )

    return {
        "comparisons": comparisons,
        "metadata": metadata,
    }


__all__ = [
    "BUNDLE_AVAILABLE",
    "test_result_to_stats",
    "save_stats",
    "load_stats",
]

# EOF
