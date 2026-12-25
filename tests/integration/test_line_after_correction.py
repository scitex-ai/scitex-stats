"""After a correction every line that is printed holds the corrected p, and says so.

Up to 1.5.3 ``correct_holm`` and the others copied the lines of the test: the APA line,
``formatted``, the bracket of a figure and the bands of an exported report all kept the
raw p, beside the stars of the corrected one.
"""

import json

import pandas as pd
import pytest
from scipy import stats
from statsmodels.stats.multicomp import pairwise_tukeyhsd
from statsmodels.stats.multitest import multipletests

from scitex_stats import posthoc_test, run_test
from scitex_stats._figrecipe_integration import annotate, to_figrecipe
from scitex_stats._plot._spec import build_plot_spec
from scitex_stats._utils._apa import apa_render, validate_apa
from scitex_stats._utils._apa._numbers import format_p
from scitex_stats._utils._normalizers import (
    export_report,
    export_summary,
    normalize_result,
)
from scitex_stats.reporting import full_report
from scitex_stats.correct import (
    correct_bonferroni,
    correct_fdr,
    correct_holm,
    correct_sidak,
)

CONTROL = [5.1, 4.8, 5.6, 5.0, 5.3, 4.9]
TREATED = [
    [5.9, 5.5, 6.4, 5.2, 6.1, 5.4],
    [5.2, 4.9, 5.4, 5.5, 5.0, 5.1],
    [6.9, 7.4, 6.2, 7.0, 6.6, 7.1],
]
#: name in statsmodels -> (function, arguments, name in the line)
METHODS = {
    "bonferroni": (correct_bonferroni, {}, "Bonferroni"),
    "holm": (correct_holm, {}, "Holm"),
    "sidak": (correct_sidak, {}, "Šidák"),
    "fdr_bh": (correct_fdr, {"method": "bh"}, "Benjamini–Hochberg"),
    "fdr_by": (correct_fdr, {"method": "by"}, "Benjamini–Yekutieli"),
}


def _tests():
    return [run_test("ttest_ind", data=CONTROL, data2=t) for t in TREATED]


def _corrected(method="bonferroni", shape=list):
    correct, arguments, _ = METHODS[method]
    rows = correct(shape(_tests()), verbose=False, **arguments)
    return rows.to_dict("records") if isinstance(rows, pd.DataFrame) else rows


def _reference(method="bonferroni"):
    """The corrected p-values of scipy and statsmodels, as they are printed."""
    raw = [stats.ttest_ind(CONTROL, t).pvalue for t in TREATED]
    name = METHODS[method][2]
    return [
        f"p_adj {format_p(p)} ({name})" for p in multipletests(raw, method=method)[1]
    ]


def _p_of(line):
    return next(part for part in line.split(", ") if part.startswith("p"))


@pytest.mark.parametrize("shape", [list, pd.DataFrame])
@pytest.mark.parametrize("method", METHODS)
def test_the_apa_line_holds_the_corrected_p_of_statsmodels(method, shape):
    # Arrange
    expected = _reference(method)
    # Act
    rows = _corrected(method, shape)
    # Assert
    assert [_p_of(r["apa"]["plain"]) for r in rows] == expected


@pytest.mark.parametrize("shape", [list, pd.DataFrame])
@pytest.mark.parametrize("method", METHODS)
def test_the_formatted_line_holds_the_corrected_p_of_statsmodels(method, shape):
    # Arrange
    expected = _reference(method)
    # Act
    rows = _corrected(method, shape)
    # Assert
    assert [_p_of(r["formatted"]) for r in rows] == expected


@pytest.mark.parametrize("method", METHODS)
def test_the_method_is_kept_in_the_result(method):
    # Arrange
    correct, arguments, _ = METHODS[method]
    # Act
    rows = correct(_tests(), verbose=False, **arguments)
    # Assert
    assert [r["correction_method"] for r in rows] == [method] * 3


@pytest.mark.parametrize("method", METHODS)
def test_the_raw_p_stays_in_the_result(method):
    # Arrange
    expected = [stats.ttest_ind(CONTROL, t).pvalue for t in TREATED]
    # Act
    rows = _corrected(method)
    # Assert
    assert [r["pvalue"] for r in rows] == pytest.approx(expected, rel=1e-12)


def test_only_the_p_of_the_line_changes():
    # Arrange
    before = _tests()[0]["apa"]["plain"]
    # Act
    after = _corrected()[0]["apa"]["plain"]
    # Assert
    assert after.replace(_p_of(after), "") == before.replace(_p_of(before), "")


def test_the_input_is_not_changed():
    # Arrange
    results = _tests()
    before = json.dumps(results, default=str)
    # Act
    correct_fdr(results, verbose=False)
    # Assert
    assert json.dumps(results, default=str) == before


def test_a_line_that_the_package_did_not_write_stays():
    # Arrange
    rows = [
        {"pvalue": p, "statistic": 2.0, "formatted": "my text"} for p in (0.01, 0.2)
    ]
    # Act
    corrected = correct_bonferroni(rows, verbose=False)
    # Assert
    assert [r["formatted"] for r in corrected] == ["my text"] * 2


def test_rows_with_different_fields_are_corrected_together():
    # Arrange: a chi-square result has no n_x, a t-test no yates_correction
    rows = [_tests()[0], run_test("chi2", data=[[12, 5], [4, 14]])]
    alone = [r["apa"]["plain"].count(",") for r in rows]
    # Act
    corrected = correct_bonferroni(rows, verbose=False)
    # Assert
    assert [r["apa"]["plain"].count(",") for r in corrected] == alone


def test_a_correction_with_another_method_replaces_the_first():
    # Arrange
    first = _corrected("bonferroni")
    # Act
    second = correct_fdr(first, verbose=False)
    # Assert
    assert [_p_of(r["formatted"]) for r in second] == _reference("fdr_bh")


def test_a_result_corrected_by_an_older_version_does_not_name_a_method():
    # Arrange
    old = {**_tests()[0], "pvalue_adjusted": 0.1}
    # Act
    line = apa_render(old)["plain"]
    # Assert
    assert _p_of(line) == "p_adj = .100"


@pytest.mark.parametrize("argument, form", [("text", "plain"), ("html", "html")])
def test_the_line_passes_the_check_of_apa(argument, form):
    # Arrange
    line = {argument: _corrected()[0]["apa"][form]}
    # Act
    report = validate_apa(**line)
    # Assert
    assert report["violations"] == []


@pytest.mark.parametrize(
    "form, shown",
    [
        ("html", '<i class="stx-sym">p</i><sub>adj</sub>'),
        ("latex", r"$p_{\mathrm{adj}}$"),
    ],
)
def test_html_and_latex_name_the_corrected_p(form, shown):
    # Arrange
    result = _corrected()[0]
    # Act
    line = result["apa"][form]
    # Assert
    assert shown in line


def _spec():
    return build_plot_spec(_corrected()[0], data=CONTROL, data2=TREATED[0])


def test_the_title_of_the_figure_holds_the_corrected_p():
    # Arrange
    expected = _reference()[0].replace("p_adj", r"$\mathit{p}_{\mathrm{adj}}$")
    # Act
    title = _spec()["annotations"]["statistic"]
    # Assert
    assert title.endswith(expected)


def test_the_bracket_of_the_figure_holds_the_corrected_p():
    # Arrange
    expected = _reference()[0].replace("p_adj", r"$\mathit{p}_{\mathrm{adj}}$")
    # Act
    bracket = _spec()["annotations"]["brackets"][0]
    # Assert
    assert expected.startswith(bracket["text"])


def test_figrecipe_gets_the_corrected_p():
    # Arrange
    pytest.importorskip("figrecipe")
    rows = _corrected()
    # Act
    shown = [c["p_value"] for c in to_figrecipe(rows)["comparisons"]]
    # Assert
    assert shown == [r["pvalue_adjusted"] for r in rows]


#: Raw p of 3 tests; corrected by Bonferroni: .03, .12, .6
RAW = [{"pvalue": p, "test_method": "t"} for p in (0.01, 0.04, 0.2)]


@pytest.mark.parametrize(
    "name, shown",
    [
        ("r.html", "corrected p &lt; 0.01 (**): 0"),
        ("r.md", "- Significant (corrected p < 0.05): 1"),
        ("r.txt", "Significant (corrected p < 0.05): 1"),
    ],
)
def test_the_exported_report_counts_the_corrected_p(tmp_path, name, shown):
    # Arrange
    rows = correct_bonferroni(RAW, verbose=False)
    # Act
    path = export_report(rows, str(tmp_path / name))
    # Assert
    assert shown in open(path, encoding="utf-8").read()


def test_the_exported_summary_has_the_p_of_its_stars(tmp_path):
    # Arrange
    rows = correct_bonferroni(RAW, verbose=False)
    # Act
    path = export_summary(rows, str(tmp_path / "s.csv"))
    # Assert
    assert pd.read_csv(path, comment="#")["pvalue_adjusted"].tolist() == pytest.approx([0.03, 0.12, 0.6])


def test_the_summary_of_raw_results_has_no_empty_column(tmp_path):
    # Arrange
    target = str(tmp_path / "s.csv")
    # Act
    path = export_summary(RAW, target)
    # Assert
    assert "pvalue_adjusted" not in pd.read_csv(path, comment="#").columns


def test_a_corrected_p_is_not_held_against_a_corrected_alpha():
    # Arrange: .01 of 3 tests is .03 corrected, below .05
    row = {
        "pvalue": 0.01,
        "pvalue_adjusted": 0.03,
        "alpha": 0.05,
        "alpha_adjusted": 0.05 / 3,
    }
    # Act
    normalized = normalize_result(row)
    # Assert
    assert normalized["rejected"] is True


def test_the_full_report_lists_no_empty_sample_size():
    # Arrange
    result = _corrected()[0]
    # Act
    report = full_report(result, data=CONTROL, data2=TREATED[0])
    # Assert
    assert report["n"] == {"n_x": 6, "n_y": 6}


def test_a_figure_kept_in_the_result_holds_the_corrected_p():
    # Arrange
    results = [
        run_test("ttest_ind", data=CONTROL, data2=t, plot_spec=True) for t in TREATED
    ]
    # Act
    kept = [r["plot_spec"]["annotations"] for r in correct_holm(results, verbose=False)]
    # Assert
    assert kept == [
        build_plot_spec(r, data=CONTROL, data2=t)["annotations"]
        for r, t in zip(correct_holm(results, verbose=False), TREATED)
    ]


#: One pair lies below .05 raw and above it after Tukey's correction.
FOUR = [
    [1, 2, 3, 4, 5],
    [3.5, 4.5, 5.5, 6.5, 7.6],
    [2, 3, 4.1, 5, 6],
    [2.3, 3.3, 4.3, 5.2, 6.3],
]
FOUR_NAMES = ["A", "B", "C", "D"]


def _tukey_of_statsmodels():
    values = [v for group in FOUR for v in group]
    return pairwise_tukeyhsd(values, [n for n in FOUR_NAMES for _ in range(5)]).pvalues


def test_figrecipe_gets_the_corrected_p_of_every_pair_of_a_posthoc_result():
    # Arrange
    pytest.importorskip("figrecipe")
    result = posthoc_test(FOUR, group_names=FOUR_NAMES, method="tukey")
    # Act
    pairs = to_figrecipe(result)["comparisons"]
    # Assert
    assert [(c["p_value"], c["stars"]) for c in pairs] == [
        (pytest.approx(p, abs=1e-6), "ns") for p in _tukey_of_statsmodels()
    ]


@pytest.mark.parametrize("style, shown", [("stars", "ns"), ("p_value", "0.096")])
def test_annotate_draws_the_corrected_p_of_a_posthoc_result(style, shown):
    # Arrange
    figrecipe = pytest.importorskip("figrecipe")
    result = posthoc_test(FOUR, group_names=FOUR_NAMES, method="tukey")
    _, ax = figrecipe.subplots()
    # Act
    artists = annotate(ax, result, positions={"A": 0, "B": 1}, style=style)
    # Assert
    assert [
        a.get_text().split()[-1].replace("n.s.", "ns") for a in artists if hasattr(a, "get_text")
    ] == [shown]
