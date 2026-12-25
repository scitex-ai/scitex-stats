#!/usr/bin/env python3
# File: src/scitex_stats/_compute_again.py

"""Which tests of a stored result have to be computed again.

Up to 1.3.0 some functions gave wrong numbers (see the changelog of 1.4.0).
:func:`compute_again` reads a stored result, a single one or what
``run_all_applicable`` returned, and computes each test again from the data in
its receipt. It names a test only when its p-value, statistic or effect size
comes out differently, or when it is one of the corrected tests and the data are
not in the receipt. So a t-test of an old version is not named.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional

from ._provenance import SCHEMA
from ._verify import _recompute, _resolve_inputs

#: The first version with the corrected functions.
CORRECTED_IN = (1, 4, 0)
#: The first version whose figures compare the pairs as the report does.
FIGURES_CORRECTED_IN = (1, 4, 3)
#: Tests corrected in 1.4.0 that a stored result can hold.
CORRECTED = frozenset(
    {
        "anova_rm",
        "anova_2way",
        "brunner_munzel",
        "cochran_q",
        "friedman",
        "kendalls_w",
        "normality",
    }
)
_NUMBERS = ("pvalue", "statistic", "effect_size")
_SAME = 1e-6


def _version(text: Any) -> Optional[tuple]:
    found = re.match(r"(\d+)\.(\d+)\.(\d+)", str(text or ""))
    return tuple(int(part) for part in found.groups()) if found else None


def _receipt(row: Any) -> Optional[Dict[str, Any]]:
    receipt = row.get("provenance") if isinstance(row, dict) else None
    return (
        receipt
        if isinstance(receipt, dict) and receipt.get("schema") == SCHEMA
        else None
    )


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _differ(stored: Dict[str, Any], fresh: Dict[str, Any]) -> bool:
    for name in _NUMBERS:
        if name not in stored:
            continue
        old, new = _number(stored[name]), _number(fresh.get(name))
        if (old is None) != (new is None):
            return True
        if old is not None and not math.isclose(old, new, rel_tol=_SAME, abs_tol=1e-12):
            return True
    return False


def _groups_of(rows: List[Dict[str, Any]]) -> Optional[list]:
    """The data of the whole analysis, from the receipt of a test on all groups."""
    for row in rows:
        receipt = _receipt(row)
        if receipt is None or "groups[0]" not in receipt["inputs"]:
            continue
        inputs, checks = _resolve_inputs(receipt, {})
        if all(check["match"] for check in checks):
            return [inputs[f"groups[{i}]"] for i in range(len(inputs))]
    return None


def _again(
    row: Dict[str, Any], test_id: str, rows: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """The test computed now, or ``None`` when its data are not stored."""
    receipt = _receipt(row)
    if receipt is not None:
        inputs, checks = _resolve_inputs(receipt, {})
        if not checks or not all(check["match"] for check in checks):
            return None
        return _recompute(receipt, inputs, None)
    groups = _groups_of(rows) if test_id == "anova_rm" else None
    if groups is None:
        return None
    from ._recommend._run_all import _run_one

    return _run_one(test_id, groups, None, "two-sided")


def may_be_old(version: Any) -> bool:
    """Whether a version is one before the correction, or is not known."""
    return _before(version, CORRECTED_IN)


def figure_may_be_old(version: Any) -> bool:
    """The same for a figure, which was corrected later."""
    return _before(version, FIGURES_CORRECTED_IN)


def _before(version: Any, corrected_in: tuple) -> bool:
    made_with = _version(version)
    return made_with is None or made_with < corrected_in


def _rows(result: Any) -> List[Dict[str, Any]]:
    """The tests of a stored result: itself, or those of a whole analysis."""
    if not isinstance(result, dict):
        return []
    rows = result.get("results")
    rows = rows if isinstance(rows, list) else [result]
    return [row for row in rows if isinstance(row, dict)]


def _made_with(rows: List[Dict[str, Any]]) -> Optional[str]:
    """The version in the first receipt, when it names one."""
    for receipt in filter(None, map(_receipt, rows)):
        version = (receipt.get("versions") or {}).get("scitex-stats")
        return str(version) if _version(version) else None
    return None


def compared_groups(result: Any) -> bool:
    """Whether pairs of three or more groups were, or may have been, compared wrongly.

    Neither the comparisons (Tukey, Games-Howell, Dunnett up to 1.3.0) nor the
    figures (up to 1.4.2, Tukey after every test) are stored with a result, so
    :func:`compute_again` cannot see them.
    """
    rows = _rows(result)
    version = _made_with(rows)
    if version is None or not figure_may_be_old(version):
        return False
    return any(
        "groups[2]" in ((_receipt(row) or {}).get("inputs") or {})
        and (may_be_old(version) or _receipt(row).get("test", {}).get("name") != "anova")
        for row in rows
    )


def compute_again(result: Any) -> Optional[Dict[str, Any]]:
    """The version a stored result was made with, and the tests to compute again.

    Parameters
    ----------
    result : dict
        A result of ``run_test``, or of ``run_all_applicable``, as saved.

    Returns
    -------
    dict or None
        ``{"version": "1.3.0", "tests": ["Repeated-measures ANOVA"]}``, or
        ``None`` when nothing has to be computed again.

    Examples
    --------
    >>> import scitex_stats as ss
    >>> r = ss.run_test("ttest_ind", data=[1.0, 2.0, 3.0], data2=[2.0, 3.5, 6.0])
    >>> compute_again(r) is None
    True
    """
    rows = _rows(result)
    version = _made_with(rows)
    if version is None or not may_be_old(version):
        return None
    tests = []
    for row in rows:
        receipt = _receipt(row)
        test_id = (
            row.get("test_id") or (receipt or {}).get("test", {}).get("name") or ""
        )
        if row.get("error") or _number(row.get("pvalue")) is None:
            continue
        try:
            fresh = _again(row, test_id, rows)
            wrong = test_id in CORRECTED if fresh is None else _differ(row, fresh)
        except (ArithmeticError, LookupError, TypeError, ValueError):
            wrong = True  # refused now: the stored number is not one to rely on
        if wrong:
            tests.append(row.get("label") or row.get("test_method") or test_id)
    return {"version": version, "tests": tests} if tests else None


# EOF
