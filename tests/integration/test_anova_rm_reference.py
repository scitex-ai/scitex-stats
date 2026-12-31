"""Corrections of the repeated-measures ANOVA, against SPSS's printout and pingouin.

Up to 1.3.0 Mauchly's test failed on every input, the Greenhouse-Geisser correction
was never applied, not even with ``correction="gg"``, and only a warning said so.
"""

import warnings

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from scitex_stats.tests.parametric import test_anova_rm as anova_rm
from scitex_stats.tests.parametric._anova_helpers import mauchly_sphericity

# A. Field (2003), C8057 (Research Methods 2): Repeated Measures ANOVA,
# https://users.sussex.ac.uk/~andyf/repeatedmeasures.pdf
# Table 1 (page 3): ratings of three Santas by six elves. SPSS Output 2 (page 7) has
# Mauchly's test, SPSS Outputs 3 and 4 (pages 7 and 8) the F-tests.
SANTA = np.array(
    [[1, 3, 1], [2, 5, 3], [4, 6, 6], [5, 7, 4], [5, 9, 1], [6, 10, 3]]
)
# Table 2 (page 10): delivery times of ten elves after 1 to 5 sherries, and after 1 to
# 5 mince pies. SPSS Output 7 has Mauchly's test, SPSS Output 8 the F-tests.
SHERRY = np.array(
    [
        [10, 15, 18, 22, 37],
        [10, 18, 10, 42, 60],
        [7, 11, 28, 31, 56],
        [9, 19, 36, 45, 60],
        [15, 14, 29, 33, 37],
        [14, 13, 26, 26, 49],
        [9, 12, 19, 37, 48],
        [9, 18, 22, 31, 39],
        [12, 14, 24, 28, 53],
        [7, 11, 21, 23, 45],
    ]
)
PIES = np.array(
    [
        [9, 13, 13, 18, 22],
        [7, 14, 20, 21, 32],
        [9, 13, 24, 30, 35],
        [7, 14, 9, 20, 25],
        [14, 13, 20, 22, 29],
        [5, 12, 17, 16, 33],
        [5, 15, 12, 17, 24],
        [13, 13, 14, 17, 17],
        [12, 13, 21, 19, 22],
        [12, 14, 20, 21, 29],
    ]
)
# The main effect of the dose is a one-way analysis of each elf's mean over the two
# treats, the interaction one of the difference between them.
DOSE, TREAT_BY_DOSE = (SHERRY + PIES) / 2, SHERRY - PIES

SPHERICITY = (
    "sphericity_W",
    "sphericity_chi2",
    "sphericity_pvalue",
    "epsilon_gg",
    "epsilon_hf",
)

AUDIT = np.array([[0, 0, 2], [0, -1, 5], [0, -1, 4], [0, 0, -1], [0, -1, 2]])


def _by_hand(data, epsilon=1.0):
    """p-value from the two-way table of deviations, degrees of freedom times epsilon."""
    n, k = data.shape
    rows, columns = data.mean(1, keepdims=True), data.mean(0, keepdims=True)
    ms = n * np.sum((columns - data.mean()) ** 2) / (k - 1)
    ms_error = np.sum((data - rows - columns + data.mean()) ** 2) / ((k - 1) * (n - 1))
    return stats.f.sf(ms / ms_error, epsilon * (k - 1), epsilon * (k - 1) * (n - 1))


def _box(data):
    """Box's epsilon from the double-centred covariance matrix (no contrasts)."""
    k = data.shape[1]
    centre = np.eye(k) - 1 / k
    s = centre @ np.cov(data.T) @ centre
    return np.trace(s) ** 2 / ((k - 1) * np.sum(s**2))


def _sample(seed, n=9, k=4):
    rng = np.random.default_rng(seed)
    spread = rng.uniform(0.2, 3.0, k)
    return rng.normal(0, 1, (n, 1)) + rng.normal(0, 1, (n, k)) * spread + np.arange(k)


@pytest.mark.parametrize(
    "data, w, chi2, p, gg, hf",
    [
        (SANTA, 0.094, 9.437, 0.009, 0.525, 0.544),
        (DOSE, 0.092, 17.685, 0.043, 0.552, 0.740),
        (TREAT_BY_DOSE, 0.425, 6.350, 0.712, 0.747, 1.000),
    ],
)
def test_sphericity_is_that_of_spss(data, w, chi2, p, gg, hf):
    # Arrange
    expected = [w, chi2, p, gg, hf]
    # Act
    result = anova_rm(data)
    # Assert
    assert [result[key] for key in SPHERICITY] == pytest.approx(expected, abs=5.1e-4)


@pytest.mark.parametrize(
    "correction, df_effect, df_error, p",
    [
        ("none", 2, 10, 0.008),
        ("gg", 1.050, 5.248, 0.033),
        ("hf", 1.088, 5.439, 0.031),
        # SPSS finds sphericity violated, p = .009
        ("auto", 1.050, 5.248, 0.033),
    ],
)
def test_corrected_f_test_is_that_of_spss(correction, df_effect, df_error, p):
    # Arrange
    expected = [8.210, df_effect, df_error, p]
    # Act
    result = anova_rm(SANTA, correction=correction)
    # Assert
    assert [
        result[key] for key in ("statistic", "df_effect", "df_error", "pvalue")
    ] == pytest.approx(expected, abs=5.1e-4)


@pytest.mark.parametrize(
    "data, correction, expected",
    [
        (DOSE, "gg", [83.488, 2.209, 19.880]),
        (DOSE, "hf", [83.488, 2.958, 26.622]),
        (TREAT_BY_DOSE, "gg", [20.730, 2.989, 26.903]),
        (TREAT_BY_DOSE, "hf", [20.730, 4.000, 36.000]),
        # Violated for the dose (p = .043), not for the interaction (p = .712)
        (DOSE, "auto", [83.488, 2.209, 19.880]),
        (TREAT_BY_DOSE, "auto", [20.730, 4.000, 36.000]),
    ],
)
def test_five_conditions_are_corrected_as_in_spss(data, correction, expected):
    # Arrange
    keys = "statistic", "df_effect", "df_error"
    # Act
    result = anova_rm(data, correction=correction)
    # Assert
    assert [result[key] for key in keys] == pytest.approx(expected, abs=5.1e-4)


@pytest.mark.parametrize("correction", ["gg", "auto"])
def test_the_smallest_case_of_the_audit_is_corrected(correction):
    """p was .028, without the correction."""
    # Arrange
    expected = _by_hand(AUDIT, _box(AUDIT))
    # Act
    result = anova_rm(AUDIT, correction=correction)
    # Assert
    assert result["pvalue"] == pytest.approx(expected, rel=1e-9) == pytest.approx(
        0.072, abs=5e-4
    )


@pytest.mark.parametrize("seed", range(20))
def test_the_corrected_p_value_agrees_with_boxs_formula(seed):
    # Arrange
    data = _sample(seed)
    # Act
    result = anova_rm(data, correction="gg")
    # Assert
    assert result["pvalue"] == pytest.approx(_by_hand(data, _box(data)), rel=1e-9)


@pytest.mark.parametrize("k", [3, 4, 6])
@pytest.mark.parametrize("seed", range(10))
def test_sphericity_and_epsilons_agree_with_pingouin(seed, k):
    # Arrange
    pg = pytest.importorskip("pingouin", minversion="0.7")
    data = _sample(seed, n=k + 4, k=k)
    frame = pd.DataFrame(data)
    _, w, chi2, _, p = pg.sphericity(frame)
    epsilons = [pg.epsilon(frame, correction=c) for c in ("gg", "hf")]
    # Act
    result = anova_rm(data)
    # Assert
    # pingouin's p-value has 3 k where the expansion has 3 (k - 1), see
    # test_second_order_term_of_mauchlys_test_follows_from_the_moments.
    close = [pytest.approx(x, rel=1e-7) for x in (w, chi2, p, *epsilons)]
    close[2] = pytest.approx(p, abs=2e-4)
    assert [result[key] for key in SPHERICITY] == close


def test_auto_leaves_the_p_value_when_sphericity_is_not_violated():
    # Arrange
    data = TREAT_BY_DOSE
    # Act
    result = anova_rm(data)
    # Assert
    assert (result["correction_applied"], result["pvalue"]) == (
        "none",
        pytest.approx(_by_hand(data), rel=1e-9),
    )


def test_fewer_subjects_than_conditions_are_corrected_by_auto():
    # Arrange
    data = _sample(1, n=4, k=6)
    # Act
    result = anova_rm(data)
    # Assert
    assert (
        result["sphericity_W"],
        result["sphericity_met"],
        result["correction_applied"],
        result["pvalue"],
    ) == (
        None,
        None,
        "greenhouse-geisser",
        pytest.approx(_by_hand(data, _box(data)), rel=1e-9),
    )


def test_the_correction_does_not_need_the_test_of_sphericity():
    # Arrange
    data = SANTA
    # Act
    result = anova_rm(data, correction="gg", check_sphericity=False)
    # Assert
    assert result["pvalue"] == pytest.approx(0.033, abs=5.1e-4)


@pytest.mark.parametrize("correction", ["auto", "none", "gg", "hf"])
def test_two_conditions_are_the_paired_t_test(correction):
    # Arrange
    data = _sample(2, k=2)
    # Act
    result = anova_rm(data, correction=correction)
    # Assert
    assert result["pvalue"] == pytest.approx(stats.ttest_rel(*data.T).pvalue, rel=1e-9)


def test_no_warning_stands_in_for_a_correction():
    # Arrange
    data = SANTA
    # Act
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = anova_rm(data, correction="gg")
    # Assert
    assert result["correction_applied"] == "greenhouse-geisser"


@pytest.mark.parametrize("correction", ["none", "gg"])
@pytest.mark.parametrize(
    "offsets",
    [
        np.repeat(2**50, 4),
        (2**40) * np.arange(4),
    ],
    ids=["common-origin", "large-subject-effects"],
)
def test_pvalue_and_partial_eta_match_pingouin_after_subject_shifts(
    offsets, correction
):
    # Arrange: within-subject contrasts are invariant to adding a subject intercept.
    pg = pytest.importorskip("pingouin")
    data = np.array([[0, 0, 1], [1, 1, 1], [1, 2, 2], [2, 3, 2]], dtype=float)
    expected = pg.rm_anova(
        data=pd.DataFrame(data), correction=True, detailed=True, effsize="np2"
    ).iloc[0]
    p_column = "p_GG_corr" if correction == "gg" else "p_unc"
    # Act
    result = anova_rm(data + offsets[:, None], correction=correction)
    # Assert
    assert (result["pvalue"], result["effect_size"]) == pytest.approx(
        (expected[p_column], expected["np2"])
    )


@pytest.mark.parametrize(
    "data, correction, message",
    [
        (SANTA, "huynh", "correction must be"),
        (np.arange(12).reshape(4, 3), "gg", "cannot be applied"),
        (SANTA[:2], "hf", "at least 3 subjects"),
        (SANTA[:1], "none", "at least 2 subjects"),
        ([[1, 2, 3], [2, np.inf, 5], [1, 5, 2]], "auto", "finite"),
    ],
)
def test_what_cannot_be_computed_is_refused(data, correction, message):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match=message):
        anova_rm(data, correction=correction)


def test_a_subject_with_a_missing_value_is_left_out():
    # Arrange
    data = np.vstack([SANTA, [4, np.nan, 5]])
    # Act
    result = anova_rm(data)
    # Assert
    assert (result["pvalue"], result["n_subjects"], result["n_dropped"]) == (
        pytest.approx(0.033, abs=5.1e-4),
        6,
        1,
    )


@pytest.mark.parametrize("p", [3, 4, 5])
def test_second_order_term_of_mauchlys_test_follows_from_the_moments(p):
    """With c = -(n - 1) rho log W, log E[exp(s c)] is -df/2 log(1 - 2s) plus
    w2 ((1 - 2s)**-2 - 1); the moments of W under sphericity are known exactly."""
    # Arrange
    from scipy.special import gammaln

    m, s = 200.0, -0.5
    rho, df = 1 - (2 * p**2 + p + 2) / (6 * p * m), p * (p + 1) / 2 - 1
    h, half = -s * m * rho, (m - np.arange(p)) / 2
    log_moment = p * h * np.log(p) + gammaln(m * p / 2) - gammaln(m * p / 2 + p * h)
    log_moment += np.sum(gammaln(half + h) - gammaln(half))
    exact = (log_moment + df / 2 * np.log(1 - 2 * s)) / ((1 - 2 * s) ** -2 - 1)
    data = np.random.default_rng(3).normal(size=(201, p + 1))
    # Act
    _, chi2, pvalue = mauchly_sphericity(data)
    p1, p2 = stats.chi2.sf(chi2, df), stats.chi2.sf(chi2, df + 4)
    # Assert
    assert (pvalue - p1) / (p2 - p1) == pytest.approx(exact, rel=4e-3)
