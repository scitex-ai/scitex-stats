"""Tests for ``scitex_stats.tests.agreement._test_icc.test_icc``."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from scitex_stats.tests.agreement._test_icc import (
    interpret_icc,
    test_icc as _icc,
)


@pytest.fixture
def perfect_agreement():
    """Identical raters → ICC ≈ 1."""
    rng = np.random.default_rng(0)
    subj = rng.normal(size=20)
    return np.tile(subj.reshape(-1, 1), (1, 5))


@pytest.fixture
def random_no_agreement():
    """Independent columns → ICC ≈ 0 (often slightly negative)."""
    rng = np.random.default_rng(1)
    return rng.normal(size=(20, 5))


def test_perfect_agreement_returns_icc3k_near_one(perfect_agreement):
    # Arrange
    mat = perfect_agreement
    # Act
    out = _icc(mat, form="3,k")
    # Assert
    assert out["statistic"] > 0.99


def test_random_matrix_returns_low_icc3k(random_no_agreement):
    # Arrange
    mat = random_no_agreement
    # Act
    out = _icc(mat, form="3,k")
    # Assert
    assert out["statistic"] < 0.5


def test_icc_returns_required_keys(random_no_agreement):
    # Arrange
    mat = random_no_agreement
    # Act
    out = _icc(mat, form="3,k")
    # Assert
    for k in ("statistic", "pvalue", "df1", "df2", "F",
              "n", "k", "formatted"):
        assert k in out


def test_icc_returns_all_six_forms(random_no_agreement):
    # Arrange
    mat = random_no_agreement
    # Act
    out = _icc(mat, form="3,k")
    # Assert
    for form_key in ("ICC(1,1)", "ICC(2,1)", "ICC(3,1)",
                     "ICC(1,k)", "ICC(2,k)", "ICC(3,k)"):
        assert form_key in out


def test_form_selection_changes_top_level_statistic(random_no_agreement):
    # Arrange — non-degenerate matrix so the single / avg forms differ
    mat = random_no_agreement
    # Act
    out_single = _icc(mat, form="3,1")
    out_avg = _icc(mat, form="3,k")
    # Assert
    assert out_single["statistic"] != pytest.approx(out_avg["statistic"])


def test_unknown_form_raises_value_error(random_no_agreement):
    # Arrange
    mat = random_no_agreement
    # Act
    # (call performed inside the pytest.raises context below)
    # Assert
    with pytest.raises(ValueError):
        _icc(mat, form="bogus")


def test_one_dim_input_raises_value_error():
    # Arrange
    bad = np.arange(10.0)
    # Act
    # (call performed inside the pytest.raises context below)
    # Assert
    with pytest.raises(ValueError):
        _icc(bad)


def test_returns_dataframe_when_requested(random_no_agreement):
    # Arrange
    mat = random_no_agreement
    # Act
    out = _icc(mat, form="3,k", return_as="dataframe")
    # Assert
    assert isinstance(out, pd.DataFrame)


def test_long_format_dataframe_pivots_correctly():
    # Arrange
    long_df = pd.DataFrame({
        "subj": ["a", "a", "b", "b", "c", "c"],
        "rater": ["r1", "r2", "r1", "r2", "r1", "r2"],
        "score": [1.0, 1.2, 2.0, 1.9, 3.0, 3.1],
    })
    # Act
    out = _icc(long_df, form="3,k", subj_col="subj",
               rater_col="rater", score_col="score")
    # Assert
    assert out["n"] == 3 and out["k"] == 2


def test_interpret_icc_below_point_five_is_poor():
    # Arrange
    icc_value = 0.4
    # Act
    label = interpret_icc(icc_value)
    # Assert
    assert label == "poor"


def test_interpret_icc_below_point_seventy_five_is_moderate():
    # Arrange
    icc_value = 0.6
    # Act
    label = interpret_icc(icc_value)
    # Assert
    assert label == "moderate"


def test_interpret_icc_below_point_ninety_is_good():
    # Arrange
    icc_value = 0.8
    # Act
    label = interpret_icc(icc_value)
    # Assert
    assert label == "good"


def test_interpret_icc_at_or_above_point_ninety_is_excellent():
    # Arrange
    icc_value = 0.95
    # Act
    label = interpret_icc(icc_value)
    # Assert
    assert label == "excellent"


@pytest.fixture
def long_table():
    """Four subjects, three raters, one row for each score."""
    scores = [[1, 2, 2], [3, 3, 4], [5, 4, 5], [7, 8, 6]]
    return pd.DataFrame(
        [
            {"subj": s, "rater": r, "score": score}
            for s, row in enumerate(scores)
            for r, score in enumerate(row)
        ]
    )


def test_two_scores_of_one_rater_for_one_subject_are_refused(long_table):
    # Arrange
    twice = pd.concat([long_table, long_table.iloc[[4]].assign(score=9)])
    # Act
    call = lambda: _icc(  # noqa: E731
        twice, subj_col="subj", rater_col="rater", score_col="score"
    )
    # Assert
    with pytest.raises(ValueError, match="more than one score.*subj 1, rater 1"):
        call()


def test_the_order_of_the_rows_of_a_long_table_is_free(long_table):
    # Arrange
    shuffled = long_table.sample(frac=1, random_state=0)
    wide = long_table["score"].to_numpy().reshape(4, 3)
    # Act
    result = _icc(shuffled, subj_col="subj", rater_col="rater", score_col="score")
    # Assert
    assert result["statistic"] == pytest.approx(_icc(wide)["statistic"])


@pytest.mark.parametrize("origin", [0, 10**12, 2**50])
def test_icc_preserves_mean_squares_after_common_translation(origin):
    # Arrange
    ratings = np.array([[0, 0, 1], [1, 1, 1], [1, 2, 2], [2, 3, 2]]) + origin
    # Act
    result = _icc(ratings, form="3,1")
    # Assert: hand ANOVA gives MS(subjects) = 20/9 and MS(error) = 2/9.
    assert (result["statistic"], result["F"]) == pytest.approx((0.75, 10))


def test_icc_retains_small_residual_amid_large_subject_and_rater_effects():
    # Arrange
    scale, small = 2**20, 2.0**-10
    subjects = scale * np.arange(4)
    raters = scale * np.arange(3)
    residual = small * np.array([[1, -1, 0], [-1, 1, 0], [0, 0, 0], [0, 0, 0]])
    ratings = subjects[:, None] + raters + residual
    # Act
    result = _icc(ratings, form="3,1")
    # Assert: hand ANOVA gives MS(subjects) = 5*scale² and MS(error) = 4*small²/6.
    assert result["F"] == pytest.approx((5 * scale**2) / (4 * small**2 / 6))
