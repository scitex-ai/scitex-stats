"""Integration test for the scitex_stats → figrecipe bridge.

`_figrecipe_integration.to_figrecipe / annotate / load_and_annotate`
are thin wrappers around figrecipe's `from_scitex_stats`,
`annotate_from_stats`, and `load_stats_bundle`. The wrappers add:
- ImportError guards when figrecipe isn't installed,
- DataFrame/dict/list input handling,
- AxisWrapper unwrapping (`_axis_mpl` / `_ax`).

This exercises each entry point end-to-end with figrecipe installed.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from scitex_stats import _figrecipe_integration as fri  # noqa: E402
import scitex_stats  # noqa: E402
from scitex_stats import posthoc  # noqa: E402
from scitex_stats._utils._formatters import p2stars  # noqa: E402

figrecipe = pytest.importorskip("figrecipe")


def _stats_result():
    """A run_test-shaped result dict for two-group comparison.

    It has figrecipe's own key ``p_value``. The results of this package, with
    ``pvalue``, are tested below by what is drawn for them.
    """
    return {
        "name": "control vs treatment",
        "method": "Student's t-test (independent)",
        "p_value": 0.0022,
        "stars": "**",
        "effect_size": -0.83,
    }


def test_to_figrecipe_single_dict_case_1():
    # Arrange
    # Act
    out = fri.to_figrecipe(_stats_result())
    # Assert
    assert isinstance(out, dict)


def test_to_figrecipe_single_dict_comparisons():
    # Arrange
    # Act
    out = fri.to_figrecipe(_stats_result())
    # Assert
    assert "comparisons" in out


def test_to_figrecipe_list_input_dict():
    # Arrange
    # Act
    out = fri.to_figrecipe([_stats_result(), _stats_result()])
    # Assert
    assert isinstance(out, dict)


def test_to_figrecipe_list_input_comparisons():
    # Arrange
    # Act
    out = fri.to_figrecipe([_stats_result(), _stats_result()])
    # Assert
    assert "comparisons" in out


def test_to_figrecipe_list_input_comparisons_2():
    # Arrange
    # Act
    out = fri.to_figrecipe([_stats_result(), _stats_result()])
    # Assert
    assert len(out["comparisons"]) == 2


def test_annotate_attaches_artists_to_axes():
    """`annotate` requires a figrecipe RecordingAxes (has `add_stat_annotation`)."""
    # Arrange
    fig, ax = figrecipe.subplots()
    ax.bar(["control", "treatment"], [1.0, 2.0])
    # Act
    artists = fri.annotate(
        ax,
        _stats_result(),
        positions={"control": 0, "treatment": 1},
        style="stars",
    )
    # Assert
    assert isinstance(artists, list)
    plt.close(fig)


def test_annotate_unwraps_scitex_axis_wrapper():
    """`annotate` should look through `_axis_mpl` / `_ax` attrs."""
    # Arrange
    fig, fr_ax = figrecipe.subplots()
    fr_ax.bar(["control", "treatment"], [1.0, 2.0])

    class _Wrapper:
        _axis_mpl = fr_ax

    # Act
    artists = fri.annotate(
        _Wrapper(),
        _stats_result(),
        positions={"control": 0, "treatment": 1},
    )
    # Assert
    assert isinstance(artists, list)
    plt.close(fig)


def test_annotate_passes_through_already_converted_dict():
    # Arrange
    converted = fri.to_figrecipe(_stats_result())
    fig, ax = figrecipe.subplots()
    ax.bar(["control", "treatment"], [1.0, 2.0])
    # Act
    artists = fri.annotate(ax, converted, positions={"control": 0, "treatment": 1})
    # Assert
    assert isinstance(artists, list)
    plt.close(fig)


@pytest.mark.skipif(
    not hasattr(figrecipe, "save_stats_bundle"),
    reason="figrecipe.save_stats_bundle not available in this version",
)
def test_load_and_annotate_round_trip(tmp_path):
    """Persist a stats bundle via figrecipe, then load + annotate from disk."""
    # Arrange
    bundle_dir = tmp_path / "stats_bundle"
    bundle_dir.mkdir()
    converted = fri.to_figrecipe(_stats_result())
    bundle_path = bundle_dir / "stats.statsz"
    figrecipe.save_stats_bundle(converted, str(bundle_path))
    fig, ax = plt.subplots()
    ax.bar(["control", "treatment"], [1.0, 2.0])
    # Act
    artists = fri.load_and_annotate(
        ax, str(bundle_path), positions={"control": 0, "treatment": 1}
    )
    # Assert
    assert isinstance(artists, list)
    plt.close(fig)


# --- what is drawn for the results of this package ---------------------------
_DATA = {
    "A": [1.0, 2.0, 3.0, 2.5, 1.5],
    "B": [2.4, 3.5, 4.0, 3.5, 2.8],
    "C": [5.0, 6.0, 7.0, 6.5, 8.0],
    "D": [3.0, 3.0, 3.0, 3.0, 3.0],
    "E": [3.0, 3.0, 3.0, 3.0, 3.0],
}
_GROUPS = [_DATA[name] for name in "ABC"]


def _t_tests(pairs=("AB", "AC", "BC")):
    return [
        scitex_stats.test_ttest_ind(_DATA[a], _DATA[b], var_x=a, var_y=b, return_as="dict")
        for a, b in pairs
    ]


def _drawn(stats, style="stars"):
    """The texts that ``annotate`` writes over the groups A to E."""
    fig, ax = figrecipe.subplots()
    artists = fri.annotate(ax, stats, positions={n: i for i, n in enumerate("ABCDE")}, style=style)
    plt.close(fig)
    return [artist.get_text() for artist in artists if hasattr(artist, "get_text")]


@pytest.mark.parametrize("style", ["stars", "p_value", "both"])
@pytest.mark.parametrize("name", ["holm", "bonferroni", "sidak", "fdr"])
def test_a_table_of_corrected_results_is_drawn_like_the_list(name, style):
    # Arrange
    correction = getattr(scitex_stats.correct, f"correct_{name}")
    from_list = _drawn(correction(_t_tests()), style)
    # Act
    from_table = _drawn(correction(pd.DataFrame(_t_tests())), style)
    # Assert
    assert from_table == from_list != []


@pytest.mark.parametrize("as_table", [False, True], ids=["list", "table"])
def test_the_stars_drawn_are_those_of_the_corrected_p_value(as_table):
    # Arrange
    rows = scitex_stats.correct.correct_bonferroni(_t_tests())
    # Act
    texts = _drawn(pd.DataFrame(rows) if as_table else rows)
    # Assert
    assert texts == [p2stars(row["pvalue_adjusted"]) for row in rows] == ["ns", "***", "**"]


def test_an_undefined_comparison_in_a_table_gets_no_bracket():
    # Arrange
    table = scitex_stats.correct.correct_holm(pd.DataFrame(_t_tests(("AB", "AC", "DE"))))
    # Act
    texts = _drawn(table)
    # Assert
    assert len(texts) == 2


def test_a_result_without_a_correction_is_drawn():
    # Arrange
    [result] = _t_tests(("AC",))
    # Act
    texts = _drawn(result)
    # Assert
    assert texts == [result["stars"]]


@pytest.mark.parametrize(
    "run",
    [
        lambda: posthoc.posthoc_tukey(_GROUPS, list("ABC")),
        lambda: posthoc.posthoc_games_howell(_GROUPS, list("ABC")),
        lambda: posthoc.posthoc_dunnett(_GROUPS[0], _GROUPS[1:], ["B", "C"], control_name="A"),
    ],
    ids=["tukey", "games-howell", "dunnett"],
)
def test_a_table_of_a_post_hoc_test_is_drawn_with_its_own_stars(run):
    # Arrange
    table = run()
    # Act
    texts = _drawn(table)
    # Assert
    assert texts == list(table["pstars"])
