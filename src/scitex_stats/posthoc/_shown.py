#!/usr/bin/env python3
# File: src/scitex_stats/posthoc/_shown.py
"""The comparison of pairs that a figure and a report show after a test.

One place for both, so the same data never get two answers: which procedure
follows the test and the design (:func:`compare_pairs`), which pairs get a
bracket (:func:`bracket_pairs`), and the sentence that names the procedure or
says why there is no bracket (:func:`bracket_note`).

A person may also choose the procedure by hand (:func:`compare_chosen`): then the
table and the figure of the page show that one, from the same calculation. The
report keeps the procedure that its rule names.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Dict, List, Optional, Sequence

from scitex_stats._utils._apa import format_number

from ._auto import _BLOCKED, _canonical, run_posthoc

__all__ = [
    "CHOSEN",
    "bracket_note",
    "bracket_pairs",
    "chosen_brackets",
    "compare_chosen",
    "compare_pairs",
    "not_compared",
]

#: The procedures a person may choose by hand; all three compare independent means.
CHOSEN = {"tukey": "Tukey HSD", "games_howell": "Games–Howell", "dunnett": "Dunnett"}

_WITHIN = ("within", "paired")


def not_compared(reason: str) -> Dict[str, Any]:
    """The answer when pairs cannot be compared, with the reason."""
    return {
        "applicable": False,
        "ran": False,
        "method": None,
        "label": None,
        "correction": None,
        "omnibus": None,
        "comparisons": [],
        "flags": [],
        "references": [],
        "reason": reason,
    }


def compare_pairs(
    groups: Sequence[Sequence[float]],
    test: str,
    *,
    design: Optional[str] = None,
    **options: Any,
) -> Dict[str, Any]:
    """The comparisons that fit ``test`` and ``design``, as :func:`run_posthoc` returns them.

    Paired data are never compared as if they were independent: after a test for
    independent groups they get no comparison, and ``reason`` says so.
    """
    if design in _WITHIN and _canonical(test) not in _BLOCKED:
        return not_compared(
            "The data are paired and this test takes the groups as independent, "
            "so the pairs are not compared."
        )
    return run_posthoc(groups, test, **options)


def bracket_pairs(compared: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The significant pairs, by position: two groups may have the same name."""
    places = combinations(range(len(compared.get("group_names") or [])), 2)
    return [
        {
            "i": i,
            "j": j,
            "group_i": row["group_i"],
            "group_j": row["group_j"],
            "pvalue_adjusted": row["p_adjusted"],
        }
        for (i, j), row in zip(places, compared["comparisons"])
        if row.get("significant")
    ]


def bracket_note(compared: Optional[Dict[str, Any]]) -> str:
    """One sentence: what the brackets show, or why there are none."""
    if compared is None:
        return "No brackets: pairs were not compared."
    if not compared["ran"]:
        omnibus = compared.get("omnibus")
        if omnibus and not omnibus["significant"]:
            return f"No brackets: {omnibus['name']} is not significant, so pairs were not compared."
        return f"No brackets: {compared['reason']}"
    holm = ", Holm-adjusted" if compared["correction"] == "Holm" else ""
    by = f"{compared['label']}{holm}, α = {format_number(compared['alpha'], 2, False)}"
    if bracket_pairs(compared):
        note = f"Brackets: significant pairs ({by})."
    else:
        note = f"No brackets: no pair is significant ({by})."
    undefined = sum(row["p_adjusted"] is None for row in compared["comparisons"])
    return note + _untested(undefined)


def _untested(undefined: int) -> str:
    """The sentence for pairs whose values do not vary; empty when there is none."""
    return f" Without variation, so not tested: {undefined} of the pairs." if undefined else ""


def compare_chosen(
    method: str, groups: Sequence[Sequence[float]], names: Sequence[str], control: int = 0
) -> List[Dict[str, Any]]:
    """The rows of one procedure of :data:`CHOSEN`, as the table of the page shows them."""
    from scitex_stats import posthoc

    if method not in CHOSEN:
        raise ValueError(f"unknown comparison {method!r}: use {', '.join(CHOSEN)}")
    if method == "tukey":
        return posthoc.posthoc_tukey(groups, group_names=names, return_as="list")
    if method == "games_howell":
        return posthoc.posthoc_games_howell(groups, group_names=names, return_as="list")
    others = [i for i in range(len(groups)) if i != control]
    return posthoc.posthoc_dunnett(
        groups[control],
        [groups[i] for i in others],
        treatment_names=[names[i] for i in others],
        control_name=names[control],
        return_as="list",
    )


def chosen_brackets(method: str, groups: Sequence[Sequence[float]]) -> Dict[str, Any]:
    """``posthoc`` and ``note`` of a figure for a procedure chosen by hand, from the rows of :func:`compare_chosen`."""
    names = [str(i) for i in range(len(groups))]  # by position: two groups may have the same name
    pairs = []
    rows = compare_chosen(method, groups, names)
    for row in rows:
        ends = (row["treatment"], row["control"]) if "treatment" in row else (row["group_i"], row["group_j"])
        i, j = sorted(map(int, ends))
        if row.get("significant"):
            pairs.append({"i": i, "j": j, "group_i": i, "group_j": j, "pvalue_adjusted": row["pvalue"]})
    untested = _untested(sum(row["pvalue"] is None for row in rows))
    against = ", each group against the first" if method == "dunnett" else ""
    by = f"{CHOSEN[method]}{against}, α = {format_number(0.05, 2, False)}"
    note = f"Brackets: significant pairs ({by})." if pairs else f"No brackets: no pair is significant ({by})."
    return {"posthoc": pairs, "note": note + untested}


# EOF
