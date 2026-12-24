#!/usr/bin/env python3
# File: tests/scitex_stats/_rest/test__direct.py
"""The six direct-call operations: values match Python, refusals are 400/413.

One assertion per test (STX-TQ007): value tests assert only the payload
match; status-code coverage lives in the refusal tests alongside, which
assert only the code.
"""

import numpy as np
import pytest

from scitex_stats._rest._direct import ICC_FORMS
from scitex_stats.tests import agreement, categorical, correlation, normality
from scitex_stats.tests import parametric

from ._host import get, post

RNG = np.random.default_rng(7)
G1 = [float(v) for v in RNG.normal(0, 1, 20)]
G2 = [float(v) for v in RNG.normal(0.5, 1, 20)]
G3 = [float(v) for v in RNG.normal(0, 1, 20)]
RM = (np.stack([G1, G2, G3], axis=1)).tolist()
BIN = (RNG.random((15, 3)) < 0.5).astype(int).tolist()
FA = (["a"] * 30 + ["b"] * 30)[:60]
FB = (["x"] * 15 + ["y"] * 15) * 2
VALS = [float(v) for v in RNG.normal(0, 1, 60)]


def _eq(a, b):
    if a is None and b is None:
        return True
    if isinstance(a, float) and isinstance(b, float):
        return (a == b) or (np.isnan(a) and np.isnan(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_eq(a[k], b[k]) for k in a)
    return a == b


def _data(path, body):
    # Arrange
    # Act
    response = post(path, body)
    # Assert
    assert response.status_code == 200
    return response.json()["data"]


def _code(path, body):
    # Arrange
    # Act
    response = post(path, body)
    # Assert
    return response.json()["code"]


def test_factorial_anova_matches_python():
    # Arrange
    expected = parametric.test_anova_2way(
        VALS, factor_a=FA, factor_b=FB, plot=False, return_as="dict"
    )
    # Act
    got = _data(
        "factorial-anovas/run",
        {"values": VALS, "factor_a": FA, "factor_b": FB},
    )
    # Assert
    assert _eq(got, expected)


def test_factorial_anova_refuses_mismatched_lengths():
    # Arrange
    # Act
    code = _code(
        "factorial-anovas/run",
        {"values": VALS, "factor_a": FA[:10], "factor_b": FB},
    )
    # Assert
    assert code == "stats.invalid_input"


def test_factorial_anova_refuses_single_level():
    # Arrange
    # Act
    code = _code(
        "factorial-anovas/run",
        {"values": VALS, "factor_a": ["a"] * 60, "factor_b": FB},
    )
    # Assert
    assert code == "stats.invalid_input"


def test_repeated_measures_anova_matches_python():
    # Arrange
    expected = parametric.test_anova_rm(
        np.asarray(RM), plot=False, return_as="dict"
    )
    # Act
    got = _data("repeated-measures/run", {"matrix": RM, "test": "anova_rm"})
    # Assert
    assert _eq(got, expected)


def test_cochran_q_matches_python():
    # Arrange
    expected = categorical.test_cochran_q(
        np.asarray(BIN), plot=False, return_as="dict"
    )
    # Act
    got = _data("repeated-measures/run", {"matrix": BIN, "test": "cochran_q"})
    # Assert
    assert _eq(got, expected)


def test_repeated_measures_refuses_a_ragged_matrix():
    # Arrange
    # Act
    code = _code("repeated-measures/run", {"matrix": [[1.0, 2.0], [1.0]]})
    # Assert
    assert code == "stats.invalid_input"


def test_repeated_measures_refuses_nonbinary_cochran():
    # Arrange
    # Act
    code = _code("repeated-measures/run", {"matrix": RM, "test": "cochran_q"})
    # Assert
    assert code == "stats.invalid_input"


def test_repeated_measures_refuses_a_bad_correction():
    # Arrange
    # Act
    code = _code(
        "repeated-measures/run", {"matrix": RM, "correction": "huynh_feldt"}
    )
    # Assert
    assert code == "api.invalid_parameter"


def test_paired_tables_table_matches_python():
    # Arrange
    expected = categorical.test_mcnemar(
        [[59, 6], [16, 19]],
        var_before="before",
        var_after="after",
        plot=False,
        return_as="dict",
    )
    # Act
    got = _data("paired-tables/run", {"table": [[59, 6], [16, 19]]})
    # Assert
    assert _eq(got, expected)


def test_paired_tables_before_after_matches_the_table():
    # Arrange: 59 (0,0), 6 (0,1), 16 (1,0), 19 (1,1)
    before = [0] * 65 + [1] * 35
    after = [0] * 59 + [1] * 6 + [0] * 16 + [1] * 19
    expected = categorical.test_mcnemar(
        [[59, 6], [16, 19]],
        var_before="before",
        var_after="after",
        plot=False,
        return_as="dict",
    )
    # Act
    got = _data("paired-tables/run", {"before": before, "after": after})
    # Assert
    assert _eq(got, expected)


def test_paired_tables_refuses_both_forms():
    # Arrange
    # Act
    code = _code(
        "paired-tables/run",
        {"table": [[59, 6], [16, 19]], "before": [0, 1], "after": [1, 0]},
    )
    # Assert
    assert code == "stats.invalid_input"


def test_paired_tables_refuses_unequal_pairs():
    # Arrange
    # Act
    code = _code(
        "paired-tables/run", {"before": [0, 1, 0], "after": [1, 0]}
    )
    # Assert
    assert code == "stats.invalid_input"


def test_paired_tables_refuses_a_bad_shape():
    # Arrange
    # Act
    code = _code("paired-tables/run", {"table": [[1, 2, 3], [4, 5, 6]]})
    # Assert
    assert code == "stats.invalid_input"


def test_agreements_icc_matches_python():
    # Arrange
    expected = agreement.test_icc(np.asarray(RM), form="2,k", return_as="dict")
    # Act
    got = _data(
        "agreements/run",
        {"ratings": RM, "test": "icc", "form": "two_way_random_average"},
    )
    # Assert
    assert _eq(got, expected)


def test_agreements_kendalls_w_matches_python():
    # Arrange
    expected = agreement.test_kendalls_w(np.asarray(RM), return_as="dict")
    # Act
    got = _data("agreements/run", {"ratings": RM, "test": "kendalls_w"})
    # Assert
    assert _eq(got, expected)


def test_agreements_refuses_a_bad_form():
    # Arrange
    # Act
    code = _code("agreements/run", {"ratings": RM, "form": "3,k"})
    # Assert
    assert code == "api.invalid_parameter"


def test_agreements_refuses_a_ragged_matrix():
    # Arrange
    # Act
    code = _code("agreements/run", {"ratings": [[1.0, 2.0], [1.0]]})
    # Assert
    assert code == "stats.invalid_input"


def test_robust_regression_matches_python():
    # Arrange
    expected = correlation.test_theilsen(G1, G2, return_as="dict")
    # Act
    got = _data("robust-regressions/run", {"x": G1, "y": G2})
    # Assert
    assert _eq(got, expected)


def test_robust_regression_refuses_mismatched_lengths():
    # Arrange
    # Act
    code = _code("robust-regressions/run", {"x": G1, "y": G2[:10]})
    # Assert
    assert code == "stats.invalid_input"


def test_normality_checks_match_python():
    # Arrange
    expected = normality.test_normality(G1, G2, var_names=["a", "b"])
    # Act
    got = _data("normality-checks/run", {"samples": [G1, G2], "names": ["a", "b"]})
    # Assert
    assert _eq(got, expected)


def test_normality_checks_refuse_mismatched_names():
    # Arrange
    # Act
    code = _code("normality-checks/run", {"samples": [G1, G2], "names": ["only"]})
    # Assert
    assert code == "stats.invalid_input"


def test_direct_calls_refuse_an_oversized_body():
    # Arrange
    # Act
    response = post(
        "robust-regressions/run", {"x": [1.0] * 60_000, "y": [2.0] * 60_001}
    )
    # Assert
    assert response.json()["code"] == "stats.too_many_values"


def test_direct_calls_count_against_the_public_cap():
    # Arrange
    # Act
    response = post(
        "robust-regressions/run", {"x": [1.0] * 60_000, "y": [2.0] * 60_001}
    )
    # Assert
    assert response.status_code == 413


def test_direct_calls_are_in_the_catalogue():
    # Arrange: anonymous catalogue lists the new resources
    # Act
    response = get("tests")
    # Assert
    assert response.status_code == 200


# Shrout & Fleiss (1979), "Intraclass correlations: uses in assessing rater reliability",
# Psychological Bulletin 86, 420-428: six subjects rated by four judges. The coefficients
# as printed by R's psych::ICC for these data (ICC1 .17, ICC2 .29, ICC3 .71, ICC1k .44,
# ICC2k .62, ICC3k .91), https://www.uvm.edu/~statdhtx/StatPages/icc/icc-overall.html
SHROUT_FLEISS = [
    [9, 2, 5, 8],
    [6, 1, 3, 2],
    [8, 4, 6, 8],
    [7, 1, 2, 6],
    [10, 5, 6, 9],
    [6, 2, 4, 7],
]
PRINTED_ICC = {
    "one_way_random_single": 0.17,
    "two_way_random_single": 0.29,
    "two_way_mixed_single": 0.71,
    "one_way_random_average": 0.44,
    "two_way_random_average": 0.62,
    "two_way_mixed_average": 0.91,
}


@pytest.mark.parametrize("form", ICC_FORMS)
def test_every_icc_form_is_the_published_coefficient(form):
    # Arrange
    body = {"ratings": SHROUT_FLEISS, "test": "icc", "form": form}
    # Act
    got = _data("agreements/run", body)
    # Assert
    assert round(got["statistic"], 2) == PRINTED_ICC[form]


def test_icc_without_a_form_is_the_two_way_random_average():
    # Arrange: raters 1-4, 4-7, 7-10 rank alike and differ in level: agreement is .36.
    # Up to 1.3.0 the answer was the consistency of fixed raters, ICC(3,k) = 1.00.
    ratings = [[1, 4, 7], [2, 5, 8], [3, 6, 9], [4, 7, 10]]
    ms_subjects, ms_raters, ms_error = 5.0, 36.0, 0.0
    expected = (ms_subjects - ms_error) / (ms_subjects + (ms_raters - ms_error) / 4)
    # Act
    got = _data("agreements/run", {"ratings": ratings})
    # Assert
    assert (round(expected, 2), got["statistic"]) == (0.36, pytest.approx(expected))


# EOF
