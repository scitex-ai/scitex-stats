"""After a correction the stars, the verdict and the p beside them are of one p-value.

Up to 1.5.2 a result with p = .025 corrected to .10 was "not significant (*)": the
verdict was that of the corrected p, the star that of the raw one.
"""

import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

from scitex_stats import run_test
from scitex_stats._utils._apa import apa_render
from scitex_stats.correct import correct_bonferroni, correct_fdr, correct_holm, correct_sidak
from scitex_stats.reporting import full_report

P = [0.0004, 0.012, 0.025, 0.6]
METHODS = {
    "bonferroni": correct_bonferroni,
    "holm": correct_holm,
    "sidak": correct_sidak,
    "fdr_bh": correct_fdr,
}


def _stars(p):
    return "*" * sum(p < limit for limit in (0.05, 0.01, 0.001)) or "ns"


def _corrected(correct, pvalue=0.025):
    result = run_test("ttest_ind", data=[1, 2, 3, 4, 5.0], data2=[3, 4, 6, 6, 9.0])
    rows = correct([{**result, "pvalue": pvalue, "stars": _stars(pvalue)}] * 4, verbose=False)
    return rows[0]


@pytest.mark.parametrize("key", ["stars", "pstars"])
@pytest.mark.parametrize("shape", [list, pd.DataFrame])
@pytest.mark.parametrize("method", METHODS)
def test_stars_are_those_of_the_corrected_p_of_statsmodels(method, shape, key):
    # Arrange
    expected = [_stars(p) for p in multipletests(P, method=method)[1]]
    results = shape([{"pvalue": p, "stars": _stars(p)} for p in P])
    # Act
    rows = METHODS[method](results, verbose=False)
    # Assert
    assert pd.DataFrame(rows)[key].tolist() == expected


@pytest.mark.parametrize(
    "correct, name", [(correct_bonferroni, "Bonferroni"), (correct_sidak, "Šidák")]
)
def test_the_table_says_which_p_the_verdict_belongs_to(correct, name):
    # Arrange
    result = _corrected(correct)
    # Act
    rows = {r["key"]: (r["label_plain"], r["value_plain"]) for r in apa_render(result)["table"]}
    # Assert
    assert [rows["p"], rows["p_adjusted"][0], rows["significance"][1]] == [
        ("p value, uncorrected", ".025"),
        f"p value, corrected ({name})",
        "not significant (ns)",
    ]


def test_the_table_holds_the_corrected_p():
    # Arrange: 4 tests, so 4 * .012 = .048
    result = _corrected(correct_bonferroni, 0.012)
    # Act
    rows = {r["key"]: r["value_plain"] for r in apa_render(result)["table"]}
    # Assert
    assert (rows["p_adjusted"], rows["significance"]) == (".048", "significant (*)")


def test_a_result_without_correction_has_no_second_p():
    # Arrange
    result = run_test("ttest_ind", data=[1, 2, 3, 4, 5.0], data2=[3, 4, 6, 6, 9.0])
    # Act
    labels = [r["label_plain"] for r in result["apa"]["table"] if r["key"].startswith("p")]
    # Assert
    assert labels == ["p value", "Exact p", "Power"]


def test_the_report_puts_the_stars_beside_the_corrected_p():
    # Arrange: raw .0004 is ***, corrected .0016 is **
    result = _corrected(correct_bonferroni, 0.0004)
    # Act
    line = full_report(result, ci=(-5.0, -0.2))["formatted"]
    # Assert
    assert "*p* < .001, *p*_adj = .002 ** (Bonferroni), " in line
