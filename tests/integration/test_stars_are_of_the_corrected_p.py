"""The stars in a figure are those of the corrected p, over the right pair, on every route.

FigRecipe before 0.58.0 drew nothing for these rows when it was called directly, wrote a
whole line of text instead of stars after ``scitex_stats.correct``, and could not read a
saved bundle.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402

import scitex_stats as ss  # noqa: E402
from scitex_stats._utils._formatters import p2stars  # noqa: E402

figrecipe = pytest.importorskip("figrecipe", minversion="0.58.0")
pytest.importorskip("scitex_io")

#: Every method used here gives at least one pair other stars than its p before the correction.
_GROUPS = {
    "A": [-0.4, -1.1, 0.7, -1.1, 2.0, 0.9, -0.4, 0.6],
    "B": [2.4, 3.6, -0.1, 1.9, 1.3, 0.5, 1.9, 1.3],
    "C": [2.6, 1.0, 1.5, 1.9, 1.5, 1.5, 0.7, 1.6],
}
_PLACES = {name: x for x, name in enumerate(_GROUPS)}
_PAIRS = (("A", "B"), ("B", "C"), ("A", "C"))


def _posthoc(method):
    result = ss.posthoc_test(list(_GROUPS.values()), group_names=list(_GROUPS), method=method)
    return result["comparisons"]


def _corrected(method):
    single = [
        dict(ss.run_test("ttest_ind", data=_GROUPS[a], data2=_GROUPS[b]), group1=a, group2=b)
        for a, b in _PAIRS
    ]
    return getattr(ss.correct, f"correct_{method}")(single)


_RESULTS = {
    **{name: (_posthoc, name) for name in ("tukey", "games_howell", "dunn", "dunnett")},
    **{name: (_corrected, name) for name in ("bonferroni", "holm", "sidak", "fdr")},
}


def _through_annotate(ax, rows, tmp_path):
    ss.annotate(ax, rows, positions=_PLACES)


def _directly(ax, rows, tmp_path):
    from figrecipe.utils import annotate_from_stats, from_scitex_stats

    annotate_from_stats(ax, from_scitex_stats(rows), positions=_PLACES)


def _from_a_bundle(ax, rows, tmp_path):
    path = ss.save_stats(rows, tmp_path / "stats.zip", as_zip=True)
    ss.load_and_annotate(ax, str(path), positions=_PLACES)


def _drawn(route, rows, tmp_path):
    """The marks in the figure as {middle of the pair: text}."""
    fig, ax = figrecipe.subplots()
    ax.bar(list(_GROUPS), [1.0, 2.0, 3.0])
    route(ax, rows, tmp_path)
    marks = {
        round(text.get_position()[0], 3): text.get_text().replace("n.s.", "ns")
        for text in plt.gcf().axes[0].texts
    }
    plt.close("all")
    return marks


def _pair(row):
    keys = next(k for k in (("group", "vs_control"), ("group1", "group2"), ("group_i", "group_j"),
                            ("treatment", "control")) if k[0] in row and k[1] in row)
    return [row[key] for key in keys]


def _expected(rows):
    return {
        round(sum(_PLACES[name] for name in _pair(row)) / 2, 3): p2stars(row["pvalue_adjusted"])
        for row in rows
    }


@pytest.mark.parametrize("route", [_through_annotate, _directly, _from_a_bundle])
@pytest.mark.parametrize("method", list(_RESULTS))
def test_the_stars_over_a_pair_are_those_of_its_corrected_p(method, route, tmp_path):
    # Arrange
    make, name = _RESULTS[method]
    rows = make(name)
    # Act
    marks = _drawn(route, rows, tmp_path)
    # Assert
    assert marks == _expected(rows)


@pytest.mark.parametrize("method", list(_RESULTS))
def test_the_stars_would_be_others_without_the_correction(method):
    """Otherwise the test above would pass with the stars of the wrong p."""
    # Arrange
    make, name = _RESULTS[method]
    rows = make(name)
    before = "p_value" if make is _posthoc else "pvalue"
    # Act
    others = [row for row in rows if p2stars(row[before]) != p2stars(row["pvalue_adjusted"])]
    # Assert
    assert others != []


# EOF
