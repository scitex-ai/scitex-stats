"""Missing p values must be visible when the family size changes the verdict."""
import asyncio
import json

import numpy as np
import pytest
from scitex_stats.correct import correct_pvalues


FAMILY = [0.00253] + [0.6] * 18 + [None]


def test_missing_case_flips_the_threshold():
    observed = correct_pvalues(FAMILY)
    planned = correct_pvalues(FAMILY, n_tests=20)
    assert observed["n_tests"] == 19 and observed["n_missing"] == 1
    assert "1 of 20" in observed["warning"] and "n_tests=20" in observed["warning"]
    assert observed["corrected_pvalues"][0] == pytest.approx(0.04807)
    assert planned["corrected_pvalues"][0] == pytest.approx(0.0506)
    assert observed["reject_null"][0] and not planned["reject_null"][0]
    assert planned["n_tests"] == 20 and planned["n_observed"] == 19
    assert np.isnan(planned["corrected_pvalues"][-1])
    assert not planned["reject_null"][-1]


@pytest.mark.parametrize("method", ["holm", "fdr_by", "fdr_bh", "bonferroni", "sidak"])
def test_planned_family_matches_padding_with_ones(method):
    values = [0.001, 0.015, np.nan, 0.3]
    planned = correct_pvalues(values, method, n_tests=6)
    expected = correct_pvalues([0.001, 0.015, 0.3, 1, 1, 1], method)
    assert np.allclose(np.take(planned["corrected_pvalues"], [0, 1, 3]),
                       expected["corrected_pvalues"][:3])


@pytest.mark.parametrize("n", [0, 1, 2.5, True, "20"])
def test_bad_family_size(n):
    with pytest.raises(ValueError, match="n_tests"):
        correct_pvalues([.01, .05], n_tests=n)


def test_json_null_keeps_its_place():
    from scitex_stats._server import correct_pvalues as tool

    fn = getattr(tool, "fn", tool)
    text = asyncio.run(fn(pvalues=FAMILY, n_tests=20))
    assert "NaN" not in text
    value = json.loads(text)
    assert value["success"] and value["n_tests"] == 20
    assert value["corrected_pvalues"][-1] is None
    assert "1 of 20" in value["warning"]
