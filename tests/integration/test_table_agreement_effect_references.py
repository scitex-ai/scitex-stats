"""Compare categorical and agreement p-values and effects to other libraries."""

import json

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner
from pingouin import intraclass_corr
from scipy import stats
from scipy.stats.contingency import association
from statsmodels.stats.contingency_tables import Table2x2, cochrans_q, mcnemar

import scitex_stats as ss
from scitex_stats._cli import main

RATINGS = [
    [9, 2, 5, 8],
    [6, 1, 3, 2],
    [8, 4, 6, 8],
    [7, 1, 2, 6],
    [10, 5, 6, 9],
    [6, 2, 4, 7],
]
ICC_FORMS = ["1,1", "2,1", "3,1", "1,k", "2,k", "3,k"]
COCHRAN = [[1, 0, 0], [1, 1, 0], [1, 0, 0], [1, 0, 1]]
KENDALL = [[1, 1, 2], [2, 3, 3], [2, 2, 2], [3, 4, 4]]


def _cli(operation, body):
    result = CliRunner().invoke(main, ["tests", operation, "--body", json.dumps(body)])
    if result.exit_code:
        raise RuntimeError(result.output)
    return json.loads(result.stdout)


def _pingouin_iccs(matrix):
    frame = pd.DataFrame(matrix).rename_axis("subject").reset_index()
    ratings = frame.melt(id_vars="subject", var_name="rater", value_name="score")
    with np.errstate(invalid="ignore", divide="ignore"):
        return intraclass_corr(
            ratings, targets="subject", raters="rater", ratings="score"
        )


@pytest.mark.parametrize(
    ("counts", "correction"),
    [
        ([[8, 12], [15, 5]], True),
        ([[8, 12], [15, 5]], False),
        ([[9, 2, 4], [2, 7, 3], [4, 1, 5]], False),
        ([[4, 0], [3, 2]], True),
    ],
)
def test_chi_square_p_and_cramers_v_match_scipy(counts, correction):
    # Arrange
    table = np.asarray(counts)
    pvalue = stats.chi2_contingency(table, correction=correction).pvalue
    effect = association(table, method="cramer", correction=correction)
    # Act
    result = ss.run_test("chi2", data=counts, correction=correction)
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx((pvalue, effect))


@pytest.mark.parametrize(
    "counts", [[[5, 2], [1, 6]], [[4, 0], [3, 2]], [[0, 0], [3, 2]]]
)
def test_fisher_p_and_sample_odds_match_scipy_and_statsmodels(counts):
    # Arrange
    pvalue = stats.fisher_exact(counts).pvalue
    with np.errstate(invalid="ignore", divide="ignore"):
        odds = Table2x2(counts, shift_zeros=False).oddsratio
    # Act
    result = ss.test_fisher(counts)
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx(
        (pvalue, odds), nan_ok=True
    )


@pytest.mark.parametrize("exact", [True, False])
@pytest.mark.parametrize(("b", "c"), [(9, 2), (0, 5), (5, 0)])
def test_mcnemar_p_and_matched_odds_match_discordant_reference(b, c, exact):
    # Arrange
    table = [[10, b], [c, 20]]
    pvalue = mcnemar(table, exact=exact).pvalue
    proportion = stats.binomtest(b, b + c).statistic
    odds = proportion / (1 - proportion) if proportion != 1 else float("inf")
    # Act
    result = ss.test_mcnemar(table, exact=exact)
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx((pvalue, odds))


@pytest.mark.parametrize("exact", [True, False])
def test_mcnemar_reports_undefined_odds_without_discordance(exact):
    # Arrange
    table = [[10, 0], [0, 20]]
    pvalue = mcnemar(table, exact=True).pvalue
    # Act
    result = ss.test_mcnemar(table, exact=exact)
    # Assert
    assert (result["pvalue"], result["odds_ratio"], result["effect_size"]) == (
        pvalue,
        None,
        None,
    )


def test_mcnemar_cli_keeps_undefined_odds_as_null():
    # Arrange
    table = [[10, 0], [0, 20]]
    # Act
    result = _cli("execute-paired-tables", {"table": table})
    # Assert
    assert (
        result["pvalue"],
        result["effect_size"],
        result["effect_size_interpretation"],
    ) == (1.0, None, "undefined")


def test_cochran_q_p_and_binary_kendalls_w_match_statsmodels():
    # Arrange
    ref = cochrans_q(COCHRAN)
    n, k = np.shape(COCHRAN)
    # Act
    result = _cli("execute-repeated-measures", {"test": "cochran_q", "matrix": COCHRAN})
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx(
        (ref.pvalue, ref.statistic / (n * (k - 1)))
    )


def test_kendalls_w_p_and_effect_match_scipy_friedman_over_subjects():
    # Arrange
    ref = stats.friedmanchisquare(*KENDALL)
    n, k = np.shape(KENDALL)
    # Act
    result = _cli("execute-agreements", {"test": "kendalls_w", "ratings": KENDALL})
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx(
        (ref.pvalue, ref.statistic / (k * (n - 1)))
    )


@pytest.mark.parametrize(
    "ratings",
    [RATINGS, np.repeat(np.arange(1, 5)[:, None], 3, axis=1), np.ones((4, 3))],
    ids=["six-subjects", "perfect-agreement", "no-subject-variation"],
)
def test_all_icc_forms_match_pingouin_p_and_effect(ratings):
    # Arrange
    reference = _pingouin_iccs(ratings)
    expected = reference[["pval", "ICC"]].to_numpy()
    # Act
    results = [ss.test_icc(ratings, form=form) for form in ICC_FORMS]
    # Assert
    assert [(r["pvalue"], r["effect_size"]) for r in results] == [
        pytest.approx(tuple(row), nan_ok=True) for row in expected
    ]


def test_perfect_icc_keeps_its_pvalue_in_cli_json():
    # Arrange
    ratings = [[subject] * 3 for subject in range(1, 5)]
    expected = _pingouin_iccs(ratings).iloc[-1]
    # Act
    result = _cli("execute-agreements", {"test": "icc", "ratings": ratings})
    # Assert
    assert (result["pvalue"], result["effect_size"], result["F"]) == (
        expected.pval,
        expected.ICC,
        None,
    )


def test_perfect_agreement_with_decimal_ratings_has_zero_error():
    # Arrange
    scores = np.array([0.13, 0.7, 0.15, 0.23])
    ratings = np.repeat(scores[:, None], 3, axis=1)
    # Act
    results = [ss.test_icc(ratings, form=form) for form in ICC_FORMS]
    # Assert
    assert [(r["F"], r["pvalue"], r["effect_size"]) for r in results] == [
        (np.inf, 0.0, 1.0)
    ] * 6
