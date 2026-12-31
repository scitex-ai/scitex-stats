#!/usr/bin/env python3
# File: src/scitex_stats/_verify.py

"""Verify a scitex-stats result against its provenance receipt.

``verify(result, data=...)`` answers "is this number really what scitex-stats
computes for this data?" with four independent checks:

- ``receipt``   — the receipt's own hash matches (metadata not edited);
- ``result``    — the result's hash matches the receipt (statistics not edited);
- ``inputs``    — the supplied data (or the embedded copy) hashes to the
  recorded per-input SHA-256;
- ``recompute`` — re-running the recorded test with the recorded parameters and
  seed on that data reproduces the stored numbers within the documented
  numerical tolerances. Changes in wording and withdrawn power are noted.

``verified`` is True only when all four pass. Library-version drift is
reported as a warning (it is the usual cause of a recompute mismatch).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np

from ._provenance import SCHEMA, hash_array, hash_result, library_versions, receipt_hash
from ._utils._verify_tolerance import recompute_error

# Recorded from the caller's container (list vs ndarray, None vs NaN); not recomputable.
_CALLER_FORMAT_FIELDS = ("coercion", "none_as_nan")


def _decode_values(values: Any) -> Any:
    if isinstance(values, list):
        return [_decode_values(v) for v in values]
    if isinstance(values, dict) and "__float__" in values:
        return float(values["__float__"])
    return values


def _check(name: str, ok: Optional[bool], detail: str, **extra: Any) -> Dict[str, Any]:
    status = "skip" if ok is None else ("pass" if ok else "fail")
    return {"name": name, "status": status, "detail": detail, **extra}


def _load(result: Union[Dict[str, Any], str, Path]) -> Dict[str, Any]:
    if isinstance(result, (str, Path)):
        return json.loads(Path(result).read_text())
    return result


def _supplied_inputs(prov, data, data2, groups) -> Dict[str, Any]:
    supplied: Dict[str, Any] = {}
    if prov["api"] == "mcp.run_test":
        for i, g in enumerate([] if data is None else data):
            supplied[f"data[{i}]"] = g
    elif data is not None:
        supplied["data"] = data
    if data2 is not None:
        supplied["data2"] = data2
    for i, g in enumerate([] if groups is None else groups):
        supplied[f"groups[{i}]"] = g
    return supplied


def _resolve_inputs(prov, supplied):
    """Pick the data to verify with: caller-supplied first, else embedded values."""
    resolved, rows = {}, []
    for name, rec in prov["inputs"].items():
        origin = "supplied" if name in supplied else "embedded"
        if origin == "embedded" and "values" not in rec:
            rows.append({"input": name, "match": None, "origin": "missing"})
            continue
        try:
            kept = _decode_values(rec["values"]) if "values" in rec else None
            values = supplied[name] if origin == "supplied" else kept
            arr = np.asarray(values, dtype=float)
            kept_hash = (
                rec["sha256"] if kept is None else hash_array(np.asarray(kept, float))
            )
        except (TypeError, ValueError) as exc:
            rows.append(
                {"input": name, "match": False, "origin": origin, "error": str(exc)}
            )
            continue
        got = hash_array(arr)
        match = got == rec["sha256"] == kept_hash
        rows.append({"input": name, "match": match, "origin": origin, "sha256": got})
        resolved[name] = values
    extra = sorted(set(supplied) - set(prov["inputs"]))
    for name in extra:
        rows.append(
            {
                "input": name,
                "match": False,
                "origin": "supplied",
                "error": "not in receipt",
            }
        )
    return resolved, rows


def _recompute(
    prov: Dict[str, Any],
    inputs: Dict[str, Any],
    source_result,
    with_plot: bool = False,
    undefined_odds: bool = False,
) -> Dict[str, Any]:
    api = prov["api"]
    params = dict(prov["test"]["parameters"])
    name = prov["test"]["name"]
    if api == "run_test":
        from ._dispatch import run_test

        groups = [
            inputs[k]
            for k in sorted(inputs, key=_group_index)
            if k.startswith("groups[")
        ]
        params["plot"] = False
        params["plot_spec"] = with_plot  # not in the receipt: seen from the result
        return run_test(
            name,
            data=inputs.get("data"),
            data2=inputs.get("data2"),
            groups=groups or None,
            **params,
        )
    if api == "full_report":
        from .reporting._full_report import full_report

        if source_result is None:
            raise LookupError(
                "full_report recompute needs source_result= (the run_test result)"
            )
        receipt = (source_result.get("provenance") or {}).get("receipt_sha256")
        for key, got in (
            ("source_result_sha256", hash_result(source_result)),
            ("source_receipt_sha256", receipt),
        ):
            if got != prov.get(key):
                raise ValueError(
                    f"source_result is not the one of this report ({key} differs)"
                )
        return full_report(
            source_result, data=inputs.get("data"), data2=inputs.get("data2"), **params
        )
    if api == "mcp.run_test":
        from ._mcp._handlers._run_test import run_test_sync

        data = [inputs[k] for k in sorted(inputs, key=_group_index)]
        return run_test_sync(name, data=data, undefined_odds=undefined_odds, **params)
    raise LookupError(f"no recompute rule for api {api!r}")


def _group_index(key: str) -> int:
    return int(key[key.index("[") + 1 : -1]) if "[" in key else -1


def _comparable_integrity(integrity: Any) -> Any:
    """Drop fields describing the caller's container, which a recompute cannot reproduce."""
    if not isinstance(integrity, dict):
        return integrity
    out = dict(integrity)
    out["inputs"] = {
        name: {k: v for k, v in rep.items() if k not in _CALLER_FORMAT_FIELDS}
        for name, rep in (integrity.get("inputs") or {}).items()
    }
    return out


def _diff(stored: Dict[str, Any], fresh: Dict[str, Any]) -> List[Dict[str, Any]]:
    skip = {"provenance", "timestamp"}
    keys = sorted((set(stored) | set(fresh)) - skip)
    out = []
    for k in keys:
        a, b = stored.get(k, "<absent>"), fresh.get(k, "<absent>")
        if k == "input_integrity":
            a, b = _comparable_integrity(a), _comparable_integrity(b)
        if hash_result({"v": a}) != hash_result({"v": b}):
            out.append({"field": k, "stored": a, "recomputed": b})
    return out


# Compatibility policy for recomputation, after the receipt and inputs have
# been checked. These rules explain changes in result schema or wording.
_ADDED_FIELDS = {
    "effect_size_ci_method",
    "method_note",
    "ci_level",
    "effect_size_ci_lower",
    "effect_size_ci_upper",
    "equal_var",
}
_POWER_REASON = (
    "Welch power was withdrawn because the old estimate assumed a pooled variance."
)


def _old_welch_power(fresh):
    """The single withdrawn number, derived only from the recomputation."""
    from ._utils._power import power_ttest

    return power_ttest(
        effect_size=fresh["effect_size"],
        n1=fresh["n_x"],
        n2=fresh["n_y"],
        alpha=fresh["alpha"],
        alternative=fresh["alternative"],
        test_type="two-sample",
    )


def _spelled_number(value):
    """``inf``, ``-inf`` or ``nan`` for such a float or its name as text, else ``None``."""
    if isinstance(value, str) and value.lower().lstrip("+-") not in {
        "inf",
        "infinity",
        "nan",
    }:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if np.isfinite(number) else str(number)


def _explanation(stored, fresh, delta):
    """Accept an exact historical spelling or rendering, never a whole report."""
    field = delta["field"]
    before, after = delta["stored"], delta["recomputed"]
    prov = stored["provenance"]
    test = prov["test"]
    if field == "version" and prov["api"] == "mcp.run_test":
        if field not in stored or before == prov.get("versions", {}).get(
            "scitex-stats"
        ):
            return "Software version changed."
    if (
        field in _ADDED_FIELDS
        and field not in stored
        and (prov["api"] == "mcp.run_test" or field == "effect_size_ci_method")
    ):
        return "Additional field, absent from the saved result."
    if test["name"] == "fisher_exact" and prov["api"] == "mcp.run_test":
        from ._mcp._handlers._run_test import INFINITE_ODDS

        same = _spelled_number(before)
        if (
            field in {"statistic", "effect_size"}
            and same
            and same == _spelled_number(after)
        ):
            return "The same number, now written as text."
        if field == "warning" and field not in stored and after == INFINITE_ODDS:
            return "Additional field, absent from the saved result."
    if (
        field == "test"
        and prov["api"] == "mcp.run_test"
        and test["name"] == "anova_rm"
        and before == "Repeated Measures ANOVA"
        and after == "Repeated-measures ANOVA"
    ):
        return "The wording of the repeated-measures ANOVA name changed."
    if (
        field in {"power", "apa"}
        and prov["api"] == "run_test"
        and test["name"] in {"ttest_welch", "ttest_ind", "ttest"}
        and test["parameters"].get("equal_var") is False
        and fresh.get("equal_var") is False
        and fresh.get("power") is None
        and stored.get("power") is not None
    ):
        expected = _old_welch_power(fresh)
        error = recompute_error(
            stored["power"],
            expected,
            field="power",
            function=test.get("function"),
            alpha=stored.get("alpha"),
        )
        if error is None:
            return None
        rounding = (
            f" Relative difference from the former estimate: {error:.3g}."
            if error
            else ""
        )
        if field == "power":
            return _POWER_REASON + rounding

        # Rebuild the whole previous APA object using the fresh result. In
        # particular, compare the line, every table cell and each rendering.
        from ._utils._apa._render import apa_render

        prior = apa_render({**fresh, "power": expected})
        if (
            recompute_error(
                before,
                prior,
                field="apa",
                function=test.get("function"),
                alpha=stored.get("alpha"),
            )
            is not None
        ):
            return "The former Welch table included the withdrawn power row."
    return None


def _comparison(stored, fresh, inputs=None):
    from ._utils._verify_legacy import historical_fields

    function = fresh.get("provenance", {}).get("test", {}).get("function")
    historical = historical_fields(stored["provenance"], fresh, inputs, function)
    alpha = stored.get("alpha")
    changes, notes = [], []
    maximum = 0.0
    for delta in _diff(stored, fresh):
        reason = _explanation(stored, fresh, delta)
        field = delta["field"]
        if (
            not reason
            and field in historical
            and hash_result({"v": delta["stored"]})
            == hash_result({"v": historical[field]})
        ):
            reason = "Matches the calculation or wording used by scitex-stats 1.7.1."
        if not reason:
            before = delta["stored"]
            error = recompute_error(
                before, delta["recomputed"], field=field, function=function, alpha=alpha
            )
            if error is not None:
                reason = f"Within the recomputation tolerance (relative difference {error:.3g})."
            elif field in historical:
                error = recompute_error(
                    before,
                    historical[field],
                    field=field,
                    function=function,
                    alpha=alpha,
                )
                if error is not None:
                    reason = f"Within tolerance of the scitex-stats 1.7.1 calculation (relative difference {error:.3g})."
            if error is not None:
                maximum = max(maximum, error)
        if reason:
            notes.append({**delta, "reason": reason})
        else:
            changes.append(delta)
    if changes:
        detail = f"{len(changes)} field(s) differ"
    elif notes:
        detail = "The reported changes are listed in notes. Other numbers agree."
    else:
        detail = "recomputed result is bit-identical"
    if maximum:
        detail += f" Largest accepted relative difference: {maximum:.3g}."
    return _check("recompute", not changes, detail, differences=changes, notes=notes)


def verify(
    result: Union[Dict[str, Any], str, Path],
    data: Optional[Any] = None,
    data2: Optional[Any] = None,
    groups: Optional[Sequence[Any]] = None,
    *,
    source_result: Optional[Dict[str, Any]] = None,
    recompute: bool = True,
) -> Dict[str, Any]:
    """Check a result's receipt, input hashes and statistics; recompute to confirm.

    Parameters
    ----------
    result : dict or path
        A result carrying ``provenance`` (or a JSON file saved from one, e.g.
        via ``scitex_io.save``).
    data, data2, groups : array-like, optional
        The data you believe the result was computed from, in the same slots
        as ``run_test``. For an MCP result pass the MCP ``data`` list as
        ``data``. When omitted, the copy embedded in the receipt is used.
    source_result : dict, optional
        For a ``full_report`` result: the ``run_test`` result it was built from.
    recompute : bool, default True
        Re-run the test and compare floating-point outputs with a relative
        tolerance of 1e-10, or 1e-8 for Shapiro–Wilk W and 1e-6 for its p-value
        to account for SciPy version differences. Two-way ANOVA statistics
        and effect sizes within ``effects`` also allow an absolute difference
        of 1e-12 for rounding near zero. Decisions and the original receipt,
        result and input hashes are checked exactly. The recompute check
        reports tolerated differences and compatibility changes under notes.

    Returns
    -------
    dict
        ``{"verified": bool, "checks": [...], "summary": str}``. Each check has
        ``status`` pass / fail / skip; ``verified`` requires every check to pass.

    Examples
    --------
    >>> import scitex_stats as ss
    >>> r = ss.run_test("ttest_ind", data=[1.0, 2.0, 3.0, 4.0], data2=[2.0, 3.5, 4.0, 6.0])
    >>> ss.verify(r, data=[1.0, 2.0, 3.0, 4.0], data2=[2.0, 3.5, 4.0, 6.0])["verified"]
    True
    """
    res = _load(result)
    prov = res.get("provenance") if isinstance(res, dict) else None
    checks: List[Dict[str, Any]] = []
    if not isinstance(prov, dict) or prov.get("schema") != SCHEMA:
        checks.append(
            _check("receipt", False, f"no {SCHEMA} provenance on this result")
        )
        return {"verified": False, "checks": checks, "summary": "no provenance receipt"}

    ok = receipt_hash(prov) == prov.get("receipt_sha256")
    checks.append(
        _check("receipt", ok, "receipt hash matches" if ok else "receipt was modified")
    )

    got = hash_result(res)
    ok = got == prov.get("result_sha256")
    checks.append(
        _check(
            "result",
            ok,
            "result hash matches receipt"
            if ok
            else "result fields differ from what was recorded",
            expected=prov.get("result_sha256"),
            actual=got,
        )
    )

    inputs, rows = _resolve_inputs(prov, _supplied_inputs(prov, data, data2, groups))
    if any(r["match"] is None for r in rows):
        in_ok = None if all(r["match"] is not False for r in rows) else False
        detail = "some inputs were not embedded and not supplied"
    else:
        in_ok = all(r["match"] for r in rows)
        detail = (
            "all input hashes match"
            if in_ok
            else "input data does not match the receipt"
        )
    checks.append(_check("inputs", in_ok, detail, inputs=rows))

    if not recompute:
        checks.append(_check("recompute", None, "recompute=False"))
    elif in_ok is not True:
        checks.append(_check("recompute", None, "skipped: inputs not verified"))
    else:
        try:
            fresh = _recompute(
                prov,
                inputs,
                source_result,
                with_plot="plot_spec" in res,
                undefined_odds=_spelled_number(res.get("statistic")) == "nan",
            )
            comparison = _comparison(res, fresh, inputs)
        except Exception as exc:  # the failure itself is the finding
            checks.append(
                _check(
                    "recompute", False, f"recompute raised {type(exc).__name__}: {exc}"
                )
            )
        else:
            checks.append(comparison)

    now = library_versions()
    drift = {
        k: {"recorded": v, "current": now.get(k)}
        for k, v in prov.get("versions", {}).items()
        if now.get(k) != v
    }
    warnings = [f"version drift: {drift}"] if drift else []

    verified = all(c["status"] == "pass" for c in checks)
    failed = [c["name"] for c in checks if c["status"] != "pass"]
    summary = "verified" if verified else f"NOT verified ({', '.join(failed)})"
    for change in checks[-1].get("notes", []):
        field = change["field"]
        if field == "power":
            message = f"power: {change['reason']} The old value was {change['stored']}."
            summary += f" ({message})"
        else:
            message = f"{field}: {change['reason']}"
        warnings.append(message)
    return {
        "verified": verified,
        "test": prov["test"]["name"],
        "api": prov["api"],
        "input_sha256": prov.get("input_sha256"),
        "result_sha256": prov.get("result_sha256"),
        "checks": checks,
        "warnings": warnings,
        "summary": summary,
    }


__all__ = ["verify"]

# EOF
