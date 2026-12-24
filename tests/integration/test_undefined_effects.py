"""An effect that does not exist is "undefined", never "large"."""

import numpy as np
import pytest

from scitex_stats import effect_sizes
from scitex_stats.tests.categorical._test_chi2 import interpret_cramers_v
from scitex_stats.tests.categorical._test_cochran_q import interpret_effect_size
from scitex_stats.tests.categorical._test_mcnemar import interpret_mcnemar_or
from scitex_stats.tests.correlation._test_kendall import interpret_kendall_tau
from scitex_stats.tests.nonparametric import test_kruskal as kruskal
from scitex_stats.tests.parametric._anova_helpers import interpret_eta_squared


@pytest.mark.parametrize(
    "label",
    [
        effect_sizes.interpret_cohens_d,
        effect_sizes.interpret_cliffs_delta,
        effect_sizes.interpret_eta_squared,
        effect_sizes.interpret_epsilon_squared,
        effect_sizes.interpret_prob_superiority,
        interpret_effect_size,
        interpret_mcnemar_or,
        interpret_kendall_tau,
        interpret_eta_squared,
        lambda value: interpret_cramers_v(value, 1),
    ],
)
def test_the_label_of_nan_is_undefined(label):
    # Arrange
    missing = float("nan")
    # Act
    said = label(missing)
    # Assert
    assert said == "undefined"


def test_kruskal_on_equal_values_has_no_effect_size():
    # Arrange
    groups = [np.full(5, 3.0)] * 3
    # Act
    result = kruskal(groups)
    # Assert
    assert (np.isnan(result["effect_size"]), result["effect_size_interpretation"]) == (True, "undefined")


@pytest.mark.parametrize(
    "df_star, limits",
    [(1, (0.10, 0.30, 0.50)), (2, (0.07, 0.21, 0.35)), (3, (0.06, 0.17, 0.29)), (4, (0.05, 0.15, 0.25))],
)
def test_the_limits_of_cramers_v_follow_the_size_of_the_table(df_star, limits):
    # Arrange
    expected = ["negligible", "small", "small", "medium", "medium", "large"]
    # Act
    said = [interpret_cramers_v(x + d, df_star) for x in limits for d in (-1e-6, 1e-6)]
    # Assert
    assert said == expected


@pytest.mark.parametrize("prob, label", [(0.71, "large"), (0.29, "large"), (0.64, "medium"), (0.56, "small")])
def test_a_probability_at_a_limit_belongs_to_the_class_it_reaches(prob, label):
    # Arrange
    name = effect_sizes.interpret_prob_superiority
    # Act
    said = name(prob)
    # Assert
    assert said == label
