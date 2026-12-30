"""The methods paragraph for tables of counts."""

from __future__ import annotations

import pytest

from scitex_stats._recommend import CATALOG
from scitex_stats.reporting._pdf._methods import methods_text


def _text(primary, **more):
    given = {"primary": primary, "design": "between", "alpha": 0.05, "k": 2, "rationale_short": "a rule", **more}
    return methods_text(**given)["plain"]


@pytest.mark.parametrize("name", [spec.test_id for spec in CATALOG])
def test_every_test_the_page_recommends_has_a_methods_text(name):
    # Arrange
    primary = name
    # Act
    text = _text(primary)
    # Assert
    assert "chosen by a rule fixed before inspecting test results (a rule)" in text


@pytest.mark.parametrize("name", ["chi2", "fisher", "mcnemar"])
@pytest.mark.parametrize("word", ["mean", "median", "Normality", "variance"])
def test_the_text_of_a_table_names_nothing_that_counts_do_not_have(name, word):
    # Arrange
    primary = name
    # Act
    text = _text(primary)
    # Assert
    assert word not in text


def test_the_text_of_mcnemar_names_the_change_between_paired_answers():
    # Arrange
    primary = "mcnemar"
    # Act
    text = _text(primary, design="within")
    # Assert
    assert "The change between the two paired answers was assessed with McNemar's test with continuity correction" in text


def test_a_test_of_another_kind_is_refused_as_sensitivity_analysis():
    # Arrange
    others = ["mannwhitneyu"]
    # Act
    call = pytest.raises(ValueError, match="do not fit 'chi2'")
    # Assert
    with call:
        _text("chi2", sensitivity=others)


@pytest.mark.parametrize("primary", ["anova", "chi2", "mcnemar"])
def test_one_sided_methods_reject_a_test_without_a_direction(primary):
    # Arrange
    error = "has no one-sided form"
    # Act
    rejection = pytest.raises(ValueError, match=error)
    # Assert
    with rejection:
        _text(primary, alternative="less")


# EOF
