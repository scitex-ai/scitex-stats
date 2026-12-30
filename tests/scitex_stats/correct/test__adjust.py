"""Every correction of the package against statsmodels, printed R output and the formula.

Up to 1.3.0: ``correct_bonferroni`` ignored ``alpha`` for a list; ``correct_pvalues`` used
Benjamini-Hochberg and ``apply_multiple_correction`` no correction at all for a name they
did not know (the latter also for "sidak" and "fdr_by"); a missing p-value made every
adjusted p of ``correct_fdr`` missing; ``significant`` stayed that of the raw p-value.
"""

from decimal import Decimal, localcontext

import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

import scitex_stats as ss
from scitex_stats.auto import apply_multiple_correction
from scitex_stats.correct import (
    correct_bonferroni,
    correct_fdr,
    correct_holm,
    correct_pvalues,
    correct_sidak,
)

NAN = float("nan")
METHODS = ["bonferroni", "holm", "sidak", "fdr_bh", "fdr_by"]
P = [0.03, 0.001, 0.2, 0.011, 0.04, 0.9]


def _by_records(method, pvalues, alpha=0.05):
    records = [{"pvalue": p} for p in pvalues]
    if method in ("fdr_bh", "fdr_by"):
        rows = correct_fdr(records, alpha=alpha, method=method[-2:], verbose=False)
    else:
        function = {
            "bonferroni": correct_bonferroni,
            "holm": correct_holm,
            "sidak": correct_sidak,
        }[method]
        rows = function(records, alpha=alpha, verbose=False)
    return [r["pvalue_adjusted"] for r in rows], [bool(r["rejected"]) for r in rows]


def _by_list(method, pvalues, alpha=0.05):
    out = correct_pvalues(pvalues, method=method, alpha=alpha)
    return out["corrected_pvalues"], out["reject_null"]


def _by_auto(method, pvalues, alpha=0.05):
    rows = apply_multiple_correction([{"p_raw": p} for p in pvalues], method)
    return [r["p_adj"] for r in rows], [r["p_adj"] < alpha for r in rows]


ROUTES = [_by_records, _by_list, _by_auto]


@pytest.mark.parametrize(
    "correct, method", [(correct_holm, "holm"), (correct_sidak, "sidak")]
)
def test_corrected_dataframe_assigns_back_by_original_index(correct, method):
    # Arrange
    index = pd.Index(
        ["comparison-c", "comparison-a", "comparison-b"], name="comparison"
    )
    table = pd.DataFrame({"pvalue": [0.03, NAN, 0.01]}, index=index)
    _, adjusted, _, _ = multipletests([0.03, 0.01], method=method)
    expected = pytest.approx([adjusted[0], NAN, adjusted[1]], nan_ok=True)
    # Act
    table["adjusted"] = correct(table, verbose=False)["pvalue_adjusted"]
    # Assert
    assert table["adjusted"].tolist() == expected


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("alpha", [0.01, 0.05, 0.1])
def test_adjusted_p_and_decision_are_statsmodels(route, method, alpha):
    # Arrange
    reject, expected, _, _ = multipletests(P, alpha=alpha, method=method)
    # Act
    adjusted, rejected = route(method, P, alpha)
    # Assert
    assert (adjusted, rejected) == (pytest.approx(expected.tolist(), rel=1e-12), reject.tolist())


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("method", METHODS)
def test_a_missing_p_value_is_left_out(route, method):
    # Arrange: as R's p.adjust, which corrects for the p-values that are there
    pvalues = [0.02, NAN, 0.001, 0.03]
    reject, expected, _, _ = multipletests([0.02, 0.001, 0.03], alpha=0.05, method=method)
    # Act
    adjusted, rejected = route(method, pvalues)
    # Assert
    assert (adjusted, rejected) == (
        pytest.approx([expected[0], NAN, expected[1], expected[2]], nan_ok=True),
        [bool(reject[0]), False, bool(reject[1]), bool(reject[2])],
    )


@pytest.mark.parametrize("alpha", [0.0, 1e-18, 0.05, 1.0])
def test_sidak_adjusted_alpha_matches_high_precision_formula(alpha):
    # Arrange: only the two observed p-values determine the threshold.
    with localcontext() as context:
        context.prec = 60
        expected = float(1 - (1 - Decimal.from_float(alpha)).sqrt())
    # Act
    rows = correct_sidak(
        [{"pvalue": p} for p in [2e-19, NAN, 8e-19]], alpha, verbose=False
    )
    # Assert
    assert [r["alpha_adjusted"] for r in rows] == pytest.approx(
        [expected] * 3, rel=1e-14, abs=0
    )


def test_sidak_adjusted_alpha_preserves_extended_precision():
    # Arrange
    alpha = np.nextafter(np.longdouble(1), np.longdouble(0))
    expected = 1 - np.sqrt(1 - alpha)
    # Act
    rows = correct_sidak([{"pvalue": 0.1}, {"pvalue": 0.2}], alpha, verbose=False)
    # Assert
    assert rows[0]["alpha_adjusted"] == expected


# Printed output of R's p.adjust (here "BY") and of the Go program (Sidak, single step,
# "%.10f") for the same 50 p-values: https://rosettacode.org/wiki/P-value_correction
R_INPUT = [float(x) for x in """
4.533744e-01 7.296024e-01 9.936026e-02 9.079658e-02 1.801962e-01
8.752257e-01 2.922222e-01 9.115421e-01 4.355806e-01 5.324867e-01
4.926798e-01 5.802978e-01 3.485442e-01 7.883130e-01 2.729308e-01
8.502518e-01 4.268138e-01 6.442008e-01 3.030266e-01 5.001555e-02
3.194810e-01 7.892933e-01 9.991834e-01 1.745691e-01 9.037516e-01
1.198578e-01 3.966083e-01 1.403837e-02 7.328671e-01 6.793476e-02
4.040730e-03 3.033349e-04 1.125147e-02 2.375072e-02 5.818542e-04
3.075482e-04 8.251272e-03 1.356534e-03 1.360696e-02 3.764588e-04
1.801145e-05 2.504456e-07 3.310253e-02 9.427839e-03 8.791153e-04
2.177831e-04 9.693054e-04 6.610250e-05 2.900813e-02 5.735490e-03
""".split()]
R_BY = [float(x) for x in """
1.000000e+00 1.000000e+00 8.940844e-01 8.510676e-01 1.000000e+00
1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00
1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00
1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00 5.114323e-01
1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00 1.000000e+00
1.000000e+00 1.000000e+00 1.754486e-01 1.000000e+00 6.644618e-01
7.575031e-02 1.153102e-02 1.581959e-01 2.812089e-01 1.636176e-02
1.153102e-02 1.325863e-01 2.774239e-02 1.754486e-01 1.209832e-02
2.025930e-03 5.634031e-05 3.546073e-01 1.413926e-01 2.180552e-02
1.153102e-02 2.180552e-02 4.956812e-03 3.262838e-01 9.925057e-02
""".split()]
GO_SIDAK = [float(x) for x in """
1.0000000000 1.0000000000 0.9946598274 0.9914285749 0.9999515274
1.0000000000 0.9999999688 1.0000000000 1.0000000000 1.0000000000
1.0000000000 1.0000000000 0.9999999995 1.0000000000 0.9999998801
1.0000000000 1.0000000000 1.0000000000 0.9999999855 0.9231179729
0.9999999956 1.0000000000 1.0000000000 0.9999317605 1.0000000000
0.9983109511 1.0000000000 0.5068253940 1.0000000000 0.9703301333
0.1832692440 0.0150545753 0.4320729669 0.6993672225 0.0286818157
0.0152621104 0.3391808707 0.0656206307 0.4959194266 0.0186503726
0.0009001752 0.0000125222 0.8142104886 0.3772612062 0.0430222116
0.0108312558 0.0473319661 0.0032997780 0.7705015898 0.2499384839
""".split()]


@pytest.mark.parametrize("route", ROUTES)
def test_by_is_the_printed_output_of_r(route):
    # Arrange
    printed = pytest.approx(R_BY, rel=1e-6)
    # Act
    adjusted, _ = route("fdr_by", R_INPUT)
    # Assert
    assert adjusted == printed


@pytest.mark.parametrize("route", ROUTES)
def test_sidak_is_the_printed_output_of_another_program(route):
    # Arrange: the last of ten decimals can differ by one, the input has seven digits
    printed = pytest.approx(GO_SIDAK, abs=2e-10)
    # Act
    adjusted, _ = route("sidak", R_INPUT)
    # Assert
    assert adjusted == printed


def test_sidak_threshold_is_abdis_example():
    # Arrange: four tests at a family level of .05 are each tested at .0127. H. Abdi (2007),
    # "The Bonferonni and Sidak Corrections for Multiple Comparisons", section 2.3,
    # https://personal.utdallas.edu/~herve/Abdi-Bonferroni2007-pretty.pdf
    records = [{"pvalue": 0.0127}, {"pvalue": 0.0128}, {"pvalue": 0.5}, {"pvalue": 0.6}]
    # Act
    rows = correct_sidak(records, alpha=0.05, verbose=False)
    # Assert
    assert ([r["rejected"] for r in rows], round(rows[0]["alpha_adjusted"], 4)) == (
        [True, False, False, False],
        0.0127,
    )


def test_bonferroni_smallest_case_of_the_audit():
    # Arrange: p_adj = .03 is not below alpha = .01; 1.3.0 rejected it
    records = [{"pvalue": 0.015}, {"pvalue": 0.5}]
    # Act
    rows = correct_bonferroni(records, alpha=0.01, verbose=False)
    # Assert
    assert [(r["pvalue_adjusted"], r["rejected"], r["alpha_adjusted"]) for r in rows] == [
        (0.03, False, 0.005),
        (1.0, False, 0.005),
    ]


@pytest.mark.parametrize("correct", [correct_bonferroni, correct_holm, correct_sidak, correct_fdr])
@pytest.mark.parametrize("as_frame", [False, True])
def test_alpha_asked_for_beats_the_alpha_stored_in_a_result(correct, as_frame):
    # Arrange: every result of a test carries the alpha of that single test, .05
    records = [
        {"pvalue": 0.015, "alpha": 0.05, "significant": True},
        {"pvalue": 0.5, "alpha": 0.05, "significant": False},
    ]
    results = pd.DataFrame(records) if as_frame else records
    # Act
    rows = pd.DataFrame(correct(results, alpha=0.01, verbose=False)).to_dict("records")
    # Assert
    assert [(bool(r["rejected"]), bool(r["significant"]), r["alpha"]) for r in rows] == [
        (False, False, 0.01)
    ] * 2


@pytest.mark.parametrize("correct", [correct_bonferroni, correct_holm, correct_sidak, correct_fdr])
def test_significant_agrees_with_rejected(correct):
    # Arrange: raw p = .03 is significant alone, not after correction for four tests
    single = ss.run_test("ttest_1samp", [0.1, 0.9, 0.4, 1.3, 0.2], alternative="greater")
    results = [single, {"pvalue": 0.5}, {"pvalue": 0.6}, {"pvalue": 0.7}]
    # Act
    row = correct(results, verbose=False)[0]
    # Assert
    assert (bool(single["significant"]), bool(row["rejected"]), bool(row["significant"])) == (
        True,
        False,
        False,
    )


def test_fdr_smallest_case_of_the_audit():
    # Arrange
    records = [{"pvalue": 0.001}, {"pvalue": 0.002}, {"pvalue": NAN}]
    # Act
    rows = correct_fdr(records, verbose=False)
    # Assert
    assert [r["pvalue_adjusted"] for r in rows] == pytest.approx([0.002, 0.002, NAN], nan_ok=True)


@pytest.mark.parametrize("name", ["unknown", "BH", "hochberg", "", "none"])
def test_correct_pvalues_refuses_a_name_it_does_not_have(name):
    # Arrange
    pvalues = [0.02, 0.03]
    # Act
    call = lambda: correct_pvalues(pvalues, method=name)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="bonferroni, holm, sidak, fdr_bh, fdr_by"):
        call()


def test_apply_multiple_correction_refuses_a_name_it_does_not_have():
    # Arrange
    rows = [{"p_raw": 0.02}, {"p_raw": 0.03}]
    # Act
    call = lambda: apply_multiple_correction(rows, "hochberg")  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="bonferroni, holm, sidak, fdr_bh, fdr_by"):
        call()


@pytest.mark.parametrize("short, name", [("by", "fdr_by"), ("bh", "fdr_bh")])
def test_short_names_mean_what_they_say(short, name):
    # Arrange
    expected = correct_pvalues(P, method=name)
    # Act
    result = correct_pvalues(P, method=short)
    # Assert
    assert result == expected


def test_auto_sidak_smallest_case_of_the_audit():
    # Arrange
    rows = [{"p_raw": 0.02}, {"p_raw": 0.03}]
    # Act
    out = apply_multiple_correction(rows, "sidak")
    # Assert: 1 - .98**2 and 1 - .97**2; 1.3.0 gave .02 and .03
    assert [r["p_adj"] for r in out] == pytest.approx([0.0396, 0.0591])


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("wrong", [-0.2, 1.5, float("inf")])
def test_a_value_that_is_no_probability_is_refused(method, wrong):
    # Arrange
    pvalues = [0.01, wrong]
    # Act
    # Assert
    with pytest.raises(ValueError, match="p-values must lie between 0 and 1"):
        _by_records(method, pvalues)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("alpha", [-0.1, 2, NAN])
def test_an_impossible_alpha_is_refused_for_records(method, alpha):
    # Arrange
    pvalues = [0.01, 0.04]
    # Act
    # Assert
    with pytest.raises(ValueError, match="alpha must lie between 0 and 1"):
        _by_records(method, pvalues, alpha=alpha)


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("wrong", [{"pvalues": [0.01, -0.2]}, {"pvalues": [0.01], "alpha": 2}])
def test_correct_pvalues_refuses_both(method, wrong):
    # Arrange
    call = {"method": method, **wrong}
    # Act
    # Assert
    with pytest.raises(ValueError, match="must lie between 0 and 1"):
        correct_pvalues(**call)


@pytest.mark.parametrize("method", METHODS)
def test_a_probability_beyond_the_ends_by_rounding_counts_as_the_end(method):
    # Arrange
    pvalues = [1 + 1e-15, -1e-17]
    # Act
    adjusted = correct_pvalues(pvalues, method)["corrected_pvalues"]
    # Assert
    assert adjusted == [1.0, 0.0]


# On paper each adjusted value is 0.05, so none is below it; computed, some come out as
# 0.049999999999999996.
CORRECTIONS = {
    "bonferroni": correct_bonferroni,
    "holm": correct_holm,
    "sidak": correct_sidak,
    "fdr_bh": correct_fdr,
}


def test_an_adjusted_p_on_the_line_is_not_below_it():
    # Arrange
    pvalues = [0.01, 0.02, 0.03, 0.04, 0.05]
    # Act
    result = correct_pvalues(pvalues, method="fdr_bh", alpha=0.05)
    # Assert
    assert result["reject_null"] == [False] * 5


def test_correct_fdr_rejects_no_p_on_the_line():
    # Arrange
    pvalues = [0.01, 0.02, 0.03, 0.04, 0.05]
    # Act
    result = correct_fdr([{"pvalue": p} for p in pvalues], alpha=0.05, verbose=False)
    # Assert
    assert [(r["rejected"], r["pstars"]) for r in result] == [(False, "ns")] * 5


@pytest.mark.parametrize("name", ["bonferroni", "holm", "sidak"])
def test_the_rounding_of_the_correction_decides_no_test(name):
    """The smallest of m p-values is alpha / m (or the Sidak level): adjusted, alpha."""
    # Arrange
    def level(a, m):  # for Sidak 1 - (1 - a) ** (1 / m), without cancellation
        return -np.expm1(np.log1p(-a) / m) if name == "sidak" else a / m

    cases = [(a, m) for a in (0.05, 0.01, 0.1) for m in range(1, 60)]
    # Act
    rejected = [
        (a, m)
        for a, m in cases
        if CORRECTIONS[name](
            [{"pvalue": level(a, m)}] + [{"pvalue": 0.9}] * (m - 1), alpha=a, verbose=False
        )[0]["rejected"]
    ]
    # Assert
    assert rejected == []


@pytest.mark.parametrize("name", sorted(CORRECTIONS))
def test_an_adjusted_p_just_below_the_line_is_rejected(name):
    # Arrange
    rows = [{"pvalue": 0.05 * (1 - 1e-9)}]
    # Act
    result = CORRECTIONS[name](rows, alpha=0.05, verbose=False)
    # Assert
    assert (result[0]["rejected"], result[0]["pvalue_adjusted"] < 0.05) == (True, True)
