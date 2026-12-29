"""Missing p values must be visible when the family size changes the verdict."""
import asyncio
import json

import numpy as np
import pytest
from scitex_stats.correct import correct_pvalues


FAMILY = [0.00253] + [0.6] * 18 + [None]


def test_observed_family_counts_the_missing_case():
    # Arrange
    family = FAMILY
    # Act
    observed = correct_pvalues(family)
    # Assert
    assert (observed["n_tests"], observed["n_missing"]) == (19, 1)


def test_observed_family_warns_and_names_the_remedy():
    # Arrange
    family = FAMILY
    # Act
    warning = correct_pvalues(family)["warning"]
    # Assert
    assert ("1 of 20" in warning, "n_tests=20" in warning) == (True, True)


def test_missing_case_flips_the_threshold():
    # Arrange
    family = FAMILY
    # Act
    observed = correct_pvalues(family)
    planned = correct_pvalues(family, n_tests=20)
    # Assert
    assert (
        observed["corrected_pvalues"][0],
        planned["corrected_pvalues"][0],
        bool(observed["reject_null"][0] and not planned["reject_null"][0]),
    ) == (pytest.approx(0.04807), pytest.approx(0.0506), True)


def test_planned_family_keeps_the_missing_slot():
    # Arrange
    family = FAMILY
    # Act
    planned = correct_pvalues(family, n_tests=20)
    # Assert
    assert (
        planned["n_tests"],
        planned["n_observed"],
        bool(np.isnan(planned["corrected_pvalues"][-1])),
        not planned["reject_null"][-1],
    ) == (20, 19, True, True)


@pytest.mark.parametrize("method", ["holm", "fdr_by", "fdr_bh", "bonferroni", "sidak"])
def test_planned_family_matches_padding_with_ones(method):
    # Arrange
    values = [0.001, 0.015, np.nan, 0.3]
    expected = correct_pvalues([0.001, 0.015, 0.3, 1, 1, 1], method)
    # Act
    planned = correct_pvalues(values, method, n_tests=6)
    # Assert
    assert np.allclose(np.take(planned["corrected_pvalues"], [0, 1, 3]),
                       expected["corrected_pvalues"][:3])


@pytest.mark.parametrize("n", [0, 1, 2.5, True, "20"])
def test_bad_family_size(n):
    # Arrange
    pvalues = [.01, .05]
    # Act
    call = lambda: correct_pvalues(pvalues, n_tests=n)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="n_tests"):
        call()


def _tool_text():
    from scitex_stats._server import correct_pvalues as tool

    fn = getattr(tool, "fn", tool)
    return asyncio.run(fn(pvalues=FAMILY, n_tests=20))


def test_json_reply_has_no_nan_literal():
    # Arrange
    literal = "NaN"
    # Act
    text = _tool_text()
    # Assert
    assert literal not in text


def test_json_null_keeps_its_place():
    # Arrange
    expected = (True, 20, None, True)
    # Act
    value = json.loads(_tool_text())
    # Assert
    assert (
        bool(value["success"]),
        value["n_tests"],
        value["corrected_pvalues"][-1],
        "1 of 20" in value["warning"],
    ) == expected
