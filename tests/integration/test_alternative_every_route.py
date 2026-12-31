"""A one-sided question gets a one-sided answer or an error, for every test and route.

Up to 1.3.0 ``run_test`` dropped ``alternative`` for ``ttest_1samp``, ``ks_1samp`` and
``fisher``, the MCP tool for ``ttest_1samp`` and ``ks_1samp``, and ``run_all_applicable``
for Fisher's test: the p-value was two-sided and the receipt said "greater".

Every name a route accepts is tried here. A test added later fails until it is listed
either in ``REFERENCE`` (with SciPy's answer) or in ``NO_ONE_SIDED_FORM``.
"""

import numpy as np
import pytest
from scipy import stats

import scitex_stats as ss
from scitex_stats._dispatch import _ALIASES
from scitex_stats._mcp._handlers._run_test import _COUNTS, _TEST_DISPATCH, run_test_sync

X = [0.1, 0.9, 0.4, 1.3, 0.2, 1.1, 0.75, 0.6]
Y = [0.5, 0.35, 0.8, 1.7, 0.05, 1.45, 1.2, 1.05]
Z = [0.7, 1.6, 0.3, 2.1, 1.9, 0.15, 1.35, 2.4]
TABLE = [[8, 2], [1, 5]]
BINARY = [[1, 0, 0, 1, 1, 0], [1, 1, 0, 1, 1, 1], [0, 0, 1, 1, 0, 0]]
SIDES = ("greater", "less")

REFERENCE = {
    "test_ttest_ind": lambda side: stats.ttest_ind(X, Y, alternative=side),
    "test_ttest_rel": lambda side: stats.ttest_rel(X, Y, alternative=side),
    "test_ttest_1samp": lambda side: stats.ttest_1samp(X, 0, alternative=side),
    "test_brunner_munzel": lambda side: stats.brunnermunzel(X, Y, alternative=side),
    "test_mannwhitneyu": lambda side: stats.mannwhitneyu(X, Y, alternative=side),
    # In twentieths, the unit of the data: 0.1 - 0.5 and 0.4 - 0.8 are ties on paper,
    # but SciPy ranks the floating point differences and gives them two ranks.
    "test_wilcoxon": lambda side: stats.wilcoxon(
        np.rint(np.subtract(X, Y) * 20), alternative=side
    ),
    "test_ks_1samp": lambda side: stats.ks_1samp(X, stats.norm.cdf, alternative=side),
    "test_ks_2samp": lambda side: stats.ks_2samp(X, Y, alternative=side),
    "test_pearson": lambda side: stats.pearsonr(X, Y, alternative=side),
    "test_spearman": lambda side: stats.spearmanr(X, Y, alternative=side),
    "test_kendall": lambda side: stats.kendalltau(X, Y, alternative=side),
    "test_fisher": lambda side: stats.fisher_exact(TABLE, alternative=side),
}
NO_ONE_SIDED_FORM = {
    "levene",
    "test_anova",
    "test_anova_rm",
    "test_anova_2way",
    "test_welch_anova",
    "test_kruskal",
    "test_friedman",
    "test_chi2",
    "test_mcnemar",
    "test_cochran_q",
    "test_shapiro",
    "test_normality",
    "test_theilsen",
}
MCP_FUNCTION = {name: function for name, (_, function) in _TEST_DISPATCH.items()}
CALLS = [("run_test", name) for name in ss.available_tests()] + [
    ("mcp", name) for name in sorted(_TEST_DISPATCH)
]
ONE_SIDED = [
    c for c in CALLS if {**MCP_FUNCTION, **_ALIASES}[c[1]] not in NO_ONE_SIDED_FORM
]
OTHERS = [c for c in CALLS if c not in ONE_SIDED]


def _expected(name, side):
    if name == "ttest_welch":
        return stats.ttest_ind(X, Y, equal_var=False, alternative=side).pvalue
    return REFERENCE[{**MCP_FUNCTION, **_ALIASES}[name]](side).pvalue


def _run(route, name, side):
    if route == "run_test":
        if name in ("chi2", "fisher", "mcnemar"):
            data = {"groups": TABLE}
        elif name in ("anova", "welch_anova", "anova_rm", "kruskal", "friedman"):
            data = {"groups": [X, Y, Z]}
        elif name in ("shapiro", "ks_1samp", "ttest_1samp"):
            data = {"data": X}
        else:
            data = {"data": X, "data2": Y}
        out = ss.run_test(name, alternative=side, **data)
        return out, out["pvalue"]
    least = _COUNTS[name][0]
    if name in ("chi2", "fisher_exact", "mcnemar"):
        data = TABLE
    elif name == "cochran_q":
        data = BINARY
    elif name == "anova_2way":
        data = [X, [0, 0, 0, 0, 1, 1, 1, 1], [0, 0, 1, 1, 0, 0, 1, 1]]
    else:
        data = [X, Y, Z][: 3 if _COUNTS[name][1] is None else least]
    out = run_test_sync(name, data, alternative=side)
    return out, out.get("p_value")


def test_mcp_levene_matches_the_two_sided_reference():
    # Arrange: unequal variances in either order give the upper tail of the same F test.
    reference = stats.levene(X, Y, Z, center="median")
    # Act
    result = run_test_sync("levene", [X, Y, Z])
    # Assert
    assert (
        result["statistic"],
        result["p_value"],
        result["provenance"]["test"]["parameters"]["alternative"],
        ss.verify(result)["verified"] is True,
    ) == (
        pytest.approx(reference.statistic),
        pytest.approx(reference.pvalue),
        "two-sided",
        True,
    )


def test_every_test_is_classified():
    # Arrange
    functions = set(_ALIASES.values()) | set(MCP_FUNCTION.values())
    # Act
    classified = set(REFERENCE) | NO_ONE_SIDED_FORM
    # Assert
    assert (functions - classified, set(REFERENCE) & NO_ONE_SIDED_FORM) == (set(), set())


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("route, name", ONE_SIDED)
def test_one_sided_p_value_is_scipys(route, name, side):
    # Arrange
    expected = _expected(name, side)
    # Act
    _, p = _run(route, name, side)
    # Assert
    assert p == pytest.approx(expected, rel=1e-9)


@pytest.mark.parametrize("route, name", ONE_SIDED)
def test_one_sided_receipt_recomputes(route, name):
    # Arrange
    out, _ = _run(route, name, "greater")
    # Act
    report = ss.verify(out)
    # Assert
    assert report["verified"] is True, report


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("route, name", OTHERS)
def test_a_test_without_one_sided_form_refuses(route, name, side):
    # Arrange
    message = f"{name} has no one-sided form"
    # Act
    call = lambda: _run(route, name, side)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()


@pytest.mark.parametrize("route, name", OTHERS)
def test_a_test_without_one_sided_form_still_runs_two_sided(route, name):
    # Arrange
    side = "two-sided"
    # Act
    out, _ = _run(route, name, side)
    # Assert
    assert out["provenance"]["test"]["parameters"]["alternative"] == side


@pytest.mark.parametrize("route, name", [("run_test", "pearson"), ("mcp", "pearson")])
def test_an_unknown_alternative_is_refused(route, name):
    # Arrange
    side = "larger"
    # Act
    call = lambda: _run(route, name, side)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="Unknown alternative"):
        call()


def test_smallest_case_of_the_audit():
    # Arrange
    sample = [0.1, 0.9, 0.4, 1.3, 0.2]
    # Act
    p = ss.run_test("ttest_1samp", sample, alternative="greater")["pvalue"]
    # Assert: 1.3.0 gave the two-sided .063
    assert round(p, 3) == 0.031


def _run_all(groups, design, scale):
    out = ss.run_all_applicable(groups, design, scale=scale, alternative="greater")
    return {r["test_id"]: r for r in out["results"]}


def test_run_all_passes_the_side_to_fisher():
    # Arrange
    expected = stats.fisher_exact(TABLE, alternative="greater").pvalue
    # Act
    rows = _run_all(TABLE, "independent", "categorical")
    # Assert
    assert rows["fisher"]["pvalue"] == pytest.approx(expected, rel=1e-9)


SEPARATE = [list(row) for row in np.random.default_rng(0).normal(size=(3, 12)) + [[0], [0.3], [0.6]]]


@pytest.mark.parametrize(
    "groups, design, scale, test_id",
    [
        ([[30, 20], [15, 35]], "independent", "categorical", "chi2"),
        (SEPARATE, "independent", "continuous", "anova"),
        (SEPARATE, "independent", "continuous", "welch_anova"),
        (SEPARATE, "independent", "continuous", "kruskal"),
        ([X, Y, Z], "paired", "continuous", "anova_rm"),
        ([X, Y, Z], "paired", "continuous", "friedman"),
    ],
)
def test_run_all_gives_no_p_value_for_a_side_the_test_lacks(groups, design, scale, test_id):
    # Arrange
    reason = "no one-sided form"
    # Act
    row = _run_all(groups, design, scale)[test_id]
    # Assert
    assert (row["pvalue"], reason in row["error"]) == (None, True)
