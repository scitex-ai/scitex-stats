"""Tests for the less-common `_call_test` branches in `_dispatch`.

The integration tests cover two-sample / paired / one-sample / group
dispatch implicitly. These tests target the four still-uncovered
branches at lines 171, 208, 213-223:

- tuple unpacking when the test function returns `(result, fig)`
- `_ONE_SAMPLE_MEAN` (`ttest_1samp` with `popmean`)
- `_STACKED_GROUP` (Friedman expects column-stacked data)
- `_CONTINGENCY` (chi2 / fisher, with both `groups=` and
  `data + data2` paths)
- the final `raise ValueError` for an unrouted test_name.
"""

from __future__ import annotations

import numpy as np
import pytest

from scitex_stats import verify
from scitex_stats import test_mcnemar as _mcnemar
import scitex_stats
from scitex_stats import _dispatch
from scitex_stats._dispatch import _call_test, run_test

# ----- tuple unpacking (line 171) -------------------------------------- #


def test_run_test_unwraps_tuple_result_when_test_returns_pair_dict():
    """When `plot=True`, some test functions return `(result, fig)`.
    `run_test` should unwrap to the dict before normalising."""
    # Arrange
    rng = np.random.default_rng(0)
    g1 = rng.normal(0, 1, 25)
    g2 = rng.normal(0.5, 1, 25)
    g3 = rng.normal(1.0, 1, 25)
    # Act
    out = run_test("anova", groups=[g1, g2, g3], plot=True, json_safe=True)
    # Assert
    assert isinstance(out, dict)


def test_run_test_unwraps_tuple_result_when_test_returns_pair_value_pvalue():
    """When `plot=True`, some test functions return `(result, fig)`.
    `run_test` should unwrap to the dict before normalising."""
    # Arrange
    rng = np.random.default_rng(0)
    g1 = rng.normal(0, 1, 25)
    g2 = rng.normal(0.5, 1, 25)
    g3 = rng.normal(1.0, 1, 25)
    # Act
    out = run_test("anova", groups=[g1, g2, g3], plot=True, json_safe=True)
    # Assert
    assert "p_value" in out or "pvalue" in out


# ----- _ONE_SAMPLE_MEAN (line 208) ------------------------------------- #


def test_run_test_ttest_1samp_with_popmean_dict():
    # Arrange
    rng = np.random.default_rng(0)
    # Act
    out = run_test("ttest_1samp", data=rng.normal(3.0, 1, 50), popmean=3.0)
    # Assert
    assert isinstance(out, dict)


def test_run_test_ttest_1samp_with_popmean_value_pvalue():
    # Arrange
    rng = np.random.default_rng(0)
    # Act
    out = run_test("ttest_1samp", data=rng.normal(3.0, 1, 50), popmean=3.0)
    # Assert
    assert "p_value" in out or "pvalue" in out


# ----- _STACKED_GROUP (Friedman, line 213-214) ------------------------- #


def test_run_test_friedman_stacks_groups_into_2d():
    """Friedman expects subjects x conditions; `_call_test` builds
    that via `np.column_stack(groups)`."""
    # Arrange
    rng = np.random.default_rng(0)
    n_subj = 12
    cond1 = rng.normal(0, 1, n_subj)
    cond2 = cond1 + rng.normal(0.4, 0.3, n_subj)
    cond3 = cond1 + rng.normal(0.8, 0.3, n_subj)
    # Act
    out = run_test("friedman", groups=[cond1, cond2, cond3])
    # Assert
    assert isinstance(out, dict)


# ----- _CONTINGENCY (lines 216-221) ------------------------------------ #


def test_run_test_chi2_with_groups_2d_table_dict():
    # Arrange
    # Act
    out = run_test("chi2", groups=[[10, 20], [30, 40]])
    # Assert
    assert isinstance(out, dict)


def test_run_test_chi2_with_groups_2d_table_value_pvalue():
    # Arrange
    # Act
    out = run_test("chi2", groups=[[10, 20], [30, 40]])
    # Assert
    assert "p_value" in out or "pvalue" in out


def test_run_test_chi2_accepts_and_verifies_a_single_contingency_table():
    from scitex_stats import verify

    # Arrange
    table = np.array([[10, 2], [3, 9], [7, 5]])

    # Act
    direct = run_test("chi2", data=table)
    grouped = run_test("chi2", groups=table.tolist())
    checked = verify(direct, data=table)

    # Assert
    assert (direct["statistic"], checked["verified"]) == (grouped["statistic"], True)


def test_run_test_chi2_via_data_plus_data2_rows():
    """When `groups` is None, `_call_test` builds the table via
    `np.vstack([data, data2])`."""
    # Arrange
    # Act
    out = run_test("chi2", data=[10, 20], data2=[30, 40])
    # Assert
    assert isinstance(out, dict)


def test_run_test_fisher_with_groups_2x2():
    # Arrange
    # Act
    out = run_test("fisher", groups=[[2, 5], [8, 3]])
    # Assert
    assert isinstance(out, dict)


# ----- unknown dispatch (line 223) ------------------------------------- #


def test_call_test_raises_on_unrouted_test_name():
    """`_call_test` should raise when a test_name slips through
    `run_test`'s alias check but isn't in any category set."""

    # Arrange
    def _stub(*a, **kw):
        return {"unused": True}

    # Act
    # Assert
    with pytest.raises(ValueError, match="No dispatch rule"):
        _call_test(
            _stub,
            "_definitely_unrouted_",
            data=None,
            data2=None,
            groups=None,
            alternative="two-sided",
            plot=False,
            popmean=0.0,
            return_as="dict",
        )


@pytest.mark.parametrize("test_name", ["ttest_rel", "ttest_paired", "wilcoxon"])
@pytest.mark.parametrize("alternative", ["two-sided", "greater", "less"])
def test_paired_dispatch_preserves_requested_hypothesis(test_name, alternative):
    # Arrange
    import scitex_stats

    x = np.array([8, 10, 13, 17, 21, 25, 30, 35], dtype=float)
    y = np.array([5, 9, 9, 15, 16, 19, 23, 26], dtype=float)
    engine_name = "test_wilcoxon" if test_name == "wilcoxon" else "test_ttest_rel"
    expected = getattr(scitex_stats, engine_name)(x, y, alternative=alternative)
    # Act
    actual = run_test(test_name, data=x, data2=y, alternative=alternative)
    # Assert
    assert (
        actual["alternative"],
        actual["provenance"]["test"]["parameters"]["alternative"],
        actual["statistic"],
        actual["pvalue"],
    ) == (
        alternative,
        alternative,
        pytest.approx(expected["statistic"]),
        pytest.approx(expected["pvalue"]),
    )


@pytest.mark.parametrize("test_name", ["ttest_rel", "ttest_paired", "wilcoxon"])
@pytest.mark.parametrize("alternative", ["two-sided", "greater", "less"])
def test_paired_dispatch_matches_scipy_hypothesis(test_name, alternative):
    # Arrange
    from scipy import stats

    x = np.array([8, 10, 13, 17, 21, 25, 30, 35], dtype=float)
    y = np.array([5, 9, 9, 15, 16, 19, 23, 26], dtype=float)
    scipy_name = "wilcoxon" if test_name == "wilcoxon" else "ttest_rel"
    expected = getattr(stats, scipy_name)(x, y, alternative=alternative)
    reference = np.asarray([expected.statistic, expected.pvalue])
    # Act
    actual = run_test(test_name, data=x, data2=y, alternative=alternative)
    observed = np.asarray([actual["statistic"], actual["pvalue"]])
    # Assert
    assert observed.shape == reference.shape and np.allclose(
        observed,
        reference,
        rtol=1e-12,
        atol=1e-14,
        equal_nan=True,
    )


@pytest.mark.parametrize("test_name", ["ttest_rel", "ttest_paired", "wilcoxon"])
def test_paired_dispatch_omitted_alternative_remains_two_sided(test_name):
    # Arrange
    import scitex_stats

    x = np.array([8, 10, 13, 17, 21, 25, 30, 35], dtype=float)
    y = np.array([5, 9, 9, 15, 16, 19, 23, 26], dtype=float)
    engine_name = "test_wilcoxon" if test_name == "wilcoxon" else "test_ttest_rel"
    expected = getattr(scitex_stats, engine_name)(x, y)
    # Act
    actual = run_test(test_name, data=x, data2=y)
    # Assert
    assert (
        actual["alternative"],
        actual["provenance"]["test"]["parameters"]["alternative"],
        actual["statistic"],
        actual["pvalue"],
    ) == (
        "two-sided",
        "two-sided",
        pytest.approx(expected["statistic"]),
        pytest.approx(expected["pvalue"]),
    )


def test_embed_inputs_false_keeps_hashes_only():
    # Arrange
    x, y = [1.0, 2.0, 3.5, 4.0], [2.0, 3.0, 4.5, 6.0]
    # Act
    result = run_test("ttest_ind", data=x, data2=y, embed_inputs=False)
    # Assert
    assert "values" not in result["provenance"]["inputs"]["data"]


def test_a_hash_only_receipt_verifies_with_the_data_supplied():
    # Arrange
    from scitex_stats import verify

    x, y = [1.0, 2.0, 3.5, 4.0], [2.0, 3.0, 4.5, 6.0]
    result = run_test("ttest_ind", data=x, data2=y, embed_inputs=False)
    # Act
    report = verify(result, data=x, data2=y)
    # Assert
    assert report["verified"] is True


# ----- McNemar's test through run_test (#218) --------------------------- #

PAIRS = [[10, 60], [5, 25]]


def test_mcnemar_result_of_run_test_is_verified():
    # Arrange
    result = run_test("mcnemar", data=PAIRS)
    # Act
    check = verify(result)
    # Assert
    assert check["verified"], check["summary"]


def test_mcnemar_result_with_another_p_value_is_not_verified():
    # Arrange
    result = {**run_test("mcnemar", data=PAIRS), "pvalue": 0.5}
    # Act
    check = verify(result)
    # Assert
    assert not check["verified"]


def test_mcnemar_through_run_test_gives_the_p_value_of_the_direct_call():
    # Arrange
    direct = _mcnemar(PAIRS)["pvalue"]
    # Act
    routed = run_test("mcnemar", data=PAIRS)["pvalue"]
    # Assert
    assert routed == direct


def test_mcnemar_has_no_mean_of_the_counts():
    # Arrange
    name = "mcnemar"
    # Act
    result = run_test(name, data=PAIRS)
    # Assert
    assert "descriptives" not in result


@pytest.mark.parametrize("name", ["chi2", "fisher", "mcnemar"])
def test_a_table_given_as_data_is_drawn_as_a_table(name):
    # Arrange
    table = PAIRS
    # Act
    spec = run_test(name, data=table, plot_spec=True)["plot_spec"]
    # Assert
    assert spec["table"]["counts"] == [[10.0, 60.0], [5.0, 25.0]]


def test_mcnemar_refuses_a_table_of_three_columns():
    # Arrange
    table = [[10, 60, 3], [5, 25, 3]]
    # Act
    call = pytest.raises(ValueError, match="2×2")
    # Assert
    with call:
        run_test("mcnemar", data=table)


# EOF


# Names that ``recommend_tests`` gives (they differ from the short names here).
RECOMMENDED = [
    ("pearsonr", "pearson", {"data": [1.0, 2.0, 3.0, 4.5], "data2": [2.0, 1.0, 4.0, 6.0]}),
    ("spearmanr", "spearman", {"data": [1.0, 2.0, 3.0, 4.5], "data2": [2.0, 1.0, 4.0, 6.0]}),
    ("anova_oneway", "anova", {"groups": [[1.0, 2.0, 3.0], [2.0, 4.0, 5.0], [6.0, 7.0, 9.0]]}),
    ("anova_rm_oneway", "anova_rm", {"groups": [[1.0, 2.0, 3.0], [2.0, 4.0, 5.0], [6.0, 7.0, 9.0]]}),
    ("chi2_independence", "chi2", {"data": [[12, 5], [7, 15]]}),
    ("fisher_exact", "fisher", {"data": [[12, 5], [7, 15]]}),
]


@pytest.mark.parametrize("recommended, short, inputs", RECOMMENDED)
def test_run_test_runs_a_recommended_name_like_the_short_one(recommended, short, inputs):
    # Arrange
    expected = run_test(short, **inputs)["pvalue"]
    # Act
    result = run_test(recommended, **inputs)["pvalue"]
    # Assert
    assert result == expected


@pytest.mark.parametrize("n_groups", [1, 2, 3, 4])
@pytest.mark.parametrize("outcome", ["continuous", "ordinal", "categorical", "binary"])
@pytest.mark.parametrize("design", ["between", "within"])
def test_every_test_recommended_for_one_factor_can_be_run_by_that_name(n_groups, outcome, design):
    # Arrange
    context = scitex_stats.StatContext(
        n_groups=n_groups, sample_sizes=[20] * n_groups, outcome_type=outcome, design=design
    )
    # Act
    names = scitex_stats.recommend_tests(context, top_k=50)
    # Assert
    assert [name for name in names if _dispatch._short_name(name) not in _dispatch._ALIASES] == []


@pytest.mark.parametrize("name", ["cochran_q", "anova_2way", "anova_twoway"])
def test_run_test_names_the_function_of_a_test_that_is_called_directly(name):
    # Arrange
    function = "test_cochran_q" if name == "cochran_q" else "test_anova_2way"
    # Act
    # Assert
    with pytest.raises(ValueError, match=f"call scitex_stats.{function}"):
        run_test(name, groups=[[1, 0], [0, 1]])


def test_run_test_says_that_there_is_no_mixed_design_anova():
    # Arrange
    name = "anova_twoway_mixed"
    # Act
    # Assert
    with pytest.raises(ValueError, match="has no mixed-design ANOVA"):
        run_test(name, groups=[[1, 0], [0, 1]])


def test_two_factors_on_the_same_subjects_are_not_sent_to_the_mixed_design():
    # Arrange
    context = scitex_stats.StatContext(
        n_groups=2, sample_sizes=[20, 20], outcome_type="continuous", design="within", n_factors=2
    )
    # Act
    names = scitex_stats.recommend_tests(context, top_k=50)
    # Assert
    assert names == []
