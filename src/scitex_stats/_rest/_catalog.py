#!/usr/bin/env python3
# File: src/scitex_stats/_rest/_catalog.py

"""The catalogue of tests ``run_test`` accepts, described for a caller.

One entry per accepted name (aliases included, as
:func:`scitex_stats.available_tests` lists them): the function it runs, its
other names, a one-line description, and the request fields it reads — so an
agent can call ``POST /api/v1/stats/tests/{test_id}/run`` without reading the
source.
"""

from __future__ import annotations

from typing import Dict, List

from scitex_stats import _dispatch

#: How each test kind reads the request, in the order of ``_dispatch``.
KINDS = {
    "two_sample": {
        "sets": _dispatch._TWO_SAMPLE,
        "required": ["data", "data2"],
        "optional": ["alternative", "group_names"],
        "inputs": "data and data2: two independent samples (or, for a "
        "correlation, two paired variables of equal length)",
    },
    "paired": {
        "sets": _dispatch._PAIRED,
        "required": ["data", "data2"],
        "optional": ["alternative", "group_names"],
        "inputs": "data and data2: paired measurements of equal length",
    },
    "one_sample": {
        "sets": _dispatch._ONE_SAMPLE,
        "required": ["data"],
        "optional": ["group_names"],
        "inputs": "data: one sample",
    },
    "one_sample_mean": {
        "sets": _dispatch._ONE_SAMPLE_MEAN,
        "required": ["data"],
        "optional": ["popmean", "group_names"],
        "inputs": "data: one sample; popmean: the hypothesised mean (default 0)",
    },
    "groups": {
        "sets": _dispatch._GROUP,
        "required": ["groups"],
        "optional": ["group_names"],
        "inputs": "groups: two or more independent samples",
    },
    "repeated_groups": {
        "sets": _dispatch._STACKED_GROUP,
        "required": ["groups"],
        "optional": ["group_names"],
        "inputs": "groups: three or more conditions measured on the same "
        "subjects (equal lengths, one value per subject)",
    },
    "contingency": {
        "sets": _dispatch._CONTINGENCY,
        "required": ["groups"],
        "optional": [],
        "inputs": "groups: the contingency table, one array of counts per row "
        "(fisher: a 2 x 2 table); or data and data2 as its two rows",
    },
    "posthoc": {
        "sets": None,  # filled from POSTHOC below
        "required": ["groups"],
        "optional": ["group_names"],
        "inputs": "groups: two or more independent samples (at most "
        "MAX_POSTHOC_GROUPS); pairwise comparisons after ANOVA",
    },
}

#: Post-hoc test ids -> (method, package function, description). API contract
#: v1 migration row #63 routes the old ``api/posthoc`` through
#: ``tests/{test_id}/run``; each id runs the package's dedicated
#: implementation, the same one the calculator page uses.
POSTHOC = {
    "posthoc_tukey": (
        "tukey",
        "posthoc_tukey",
        "Tukey HSD: every pair of groups (studentized range), family-wise error controlled.",
    ),
    "posthoc_games_howell": (
        "games_howell",
        "posthoc_games_howell",
        "Games-Howell: every pair of groups without assuming equal variances.",
    ),
    "posthoc_dunnett": (
        "dunnett",
        "posthoc_dunnett",
        "Dunnett: each group versus one control group; control_group is its index (default 0).",
    ),
    "posthoc_auto": (
        "auto",
        "run_posthoc",
        "The post-hoc that fits the omnibus test, with its multiple-comparison "
        "correction: ANOVA -> Games-Howell (Tukey HSD when equal variances are "
        "declared), Welch's ANOVA -> Games-Howell, Kruskal-Wallis -> Dunn (Holm), "
        "Friedman -> Nemenyi, repeated-measures ANOVA -> paired t-tests (Holm). "
        "Runs after a significant omnibus test only, and not for paired data (design "
        "within) after a test for independent groups; otherwise says why not.",
    ),
}
KINDS["posthoc"]["sets"] = set(POSTHOC)
#: Pairwise comparisons grow as k(k-1)/2; 50 groups is 1 225 comparisons.
MAX_POSTHOC_GROUPS = 50
#: posthoc_auto bootstraps rank effect-size CIs (2 000 resamples per pair), so
#: it takes fewer groups and values.
MAX_AUTO_GROUPS = 20
MAX_AUTO_VALUES = 20_000
#: The omnibus tests run_posthoc follows (scitex_stats.posthoc.OMNIBUS_TESTS).
OMNIBUS = ("anova", "welch_anova", "kruskal", "friedman", "anova_rm")

_NOTES = {
    "ttest_welch": "Welch's t-test (unequal variances, equal_var=False).",
    "ttest": "Student's t-test for independent samples (alias of ttest_ind).",
}


def kind_of(test_id: str) -> str:
    for kind, spec in KINDS.items():
        if test_id in spec["sets"]:
            return kind
    raise LookupError(test_id)  # pragma: no cover - every alias has a kind


def _summary(function: str) -> str:
    import scitex_stats.tests as tests

    doc = (getattr(tests, function).__doc__ or "").strip()
    return doc.splitlines()[0].strip() if doc else ""


def _describe_posthoc(test_id: str) -> Dict:
    method, function, description = POSTHOC[test_id]
    spec = KINDS["posthoc"]
    required = list(spec["required"]) + (["omnibus"] if method == "auto" else [])
    optional = list(spec["optional"]) + {
        "dunnett": ["control_group"],
        "auto": ["equal_variances", "design"],
    }.get(method, [])
    return {
        "id": test_id,
        "function": function,
        "method": method,
        "aliases": [],
        "kind": "posthoc",
        "description": description,
        "inputs": spec["inputs"].replace("MAX_POSTHOC_GROUPS", str(MAX_POSTHOC_GROUPS)),
        "required": required,
        "optional": optional,
    }


def test_ids() -> List[str]:
    """Every id ``tests/{test_id}/run`` accepts: run_test names, then post-hoc."""
    return list(_dispatch.available_tests()) + list(POSTHOC)


def _reads_alternative(function: str) -> bool:
    import scitex_stats.tests as tests

    return _dispatch.has_alternative(getattr(tests, function))


def describe_test(test_id: str) -> Dict:
    """The catalogue entry of one accepted test name."""
    if test_id in POSTHOC:
        return _describe_posthoc(test_id)
    function = _dispatch._ALIASES[test_id]
    kind = kind_of(test_id)
    spec = KINDS[kind]
    optional = list(spec["optional"])
    if _reads_alternative(function) and "alternative" not in optional:
        optional.insert(0, "alternative")
    aliases = sorted(
        name
        for name, f in _dispatch._ALIASES.items()
        if f == function and name != test_id
    )
    return {
        "id": test_id,
        "function": function,
        "aliases": aliases,
        "kind": kind,
        "description": _NOTES.get(test_id) or _summary(function),
        "inputs": spec["inputs"],
        "required": list(spec["required"]),
        "optional": optional,
    }


def catalogue() -> List[Dict]:
    return [describe_test(name) for name in test_ids()]


# EOF
