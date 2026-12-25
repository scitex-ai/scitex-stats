#!/usr/bin/env python3
# File: scitex_stats/_utils/_apa/_corrected.py
"""Which p-value of a result a reader is shown, and how it is named.

After a correction for multiple comparisons that is the corrected one: the stars and
the verdict are its own. It is written ``p_adj = .048 (Holm)``.
"""

from __future__ import annotations

from typing import Any, Dict, NamedTuple, Optional

from ._numbers import is_num

_NAMES = {
    "bonferroni": "Bonferroni",
    "holm": "Holm",
    "sidak": "Šidák",
    "fdr_bh": "Benjamini–Hochberg",
    "fdr_by": "Benjamini–Yekutieli",
}


class ShownP(NamedTuple):
    value: Any
    corrected: bool
    #: `` (Holm)``, to stand after the corrected p; empty when no method is known.
    note: str


def correction_note(method: Optional[str]) -> str:
    """`` (Holm)`` for ``"holm"``; an unknown name as it is, nothing without a name."""
    if not isinstance(method, str) or method in ("", "none"):
        return ""
    return f" ({_NAMES.get(method, method)})"


def shown_p(result: Dict[str, Any]) -> ShownP:
    """The corrected p-value of *result* when it has one, else the raw one."""
    corrected = result.get("pvalue_adjusted")
    if is_num(corrected):
        return ShownP(corrected, True, correction_note(result.get("correction_method")))
    return ShownP(result.get("pvalue", result.get("p_value")), False, "")


__all__ = ["ShownP", "correction_note", "shown_p"]

# EOF
