"""Independent checks for rank-test edge inputs through the public routes."""

import json

import numpy as np
import pytest
from click.testing import CliRunner
from scipy import stats

import scitex_stats as ss
from scitex_stats._cli import main


def _wilcoxon_result(tmp_path, route, x, y):
    if route == "direct":
        return ss.test_wilcoxon(x, y, return_as="dict", verbose=False)
    if route == "dispatch":
        return ss.run_test("wilcoxon", data=x, data2=y)
    path = tmp_path / "pairs.csv"
    path.write_text(
        "x,y\n" + "\n".join(f"{a},{b if b is not None else ''}" for a, b in zip(x, y))
    )
    response = CliRunner().invoke(
        main, ["tests", "execute", "wilcoxon", str(path), "--x", "x", "--y", "y"]
    )
    return json.loads(response.stdout)


@pytest.mark.parametrize("route", ["direct", "dispatch", "cli"])
@pytest.mark.parametrize("step", [1, 0.25])
def test_wilcoxon_keeps_representable_differences_at_large_offsets(
    tmp_path, route, step
):
    # Arrange
    offset = 2**50
    x = [offset + step * d for d in (1, 2, -3, 4, -5)]
    y = [offset] * 4 + [None]
    reference = stats.wilcoxon([1, 2, -3, 4])
    # Act
    result = _wilcoxon_result(tmp_path, route, x, y)
    # Assert
    assert (
        result["statistic"],
        result["pvalue"],
        result["effect_size"],
        result["n_pairs"],
    ) == (reference.statistic, reference.pvalue, 0.4, 4)


@pytest.mark.parametrize("route", ["direct", "dispatch", "cli"])
def test_wilcoxon_keeps_one_ulp_ties_with_or_without_offset(tmp_path, route):
    # Arrange
    origin = 1e12
    step = np.spacing(origin)
    x = origin + step * np.array([1, 3, 4, 3, 5, 7])
    y = origin + step * np.array([0, 2, 3, 4, 6, 6])
    ref = stats.wilcoxon(x - y)
    fields = ("statistic", "pvalue", "effect_size")
    # Act
    results = [
        _wilcoxon_result(tmp_path, route, x - shift, y - shift) for shift in (0, origin)
    ]
    # Assert
    assert [tuple(result[key] for key in fields) for result in results] == [
        pytest.approx((ref.statistic, ref.pvalue, 1 / 3))
    ] * 2


def test_mannwhitney_rejects_a_sample_with_only_missing_values():
    # Arrange
    x, y = [None, None], [1, 2]
    # Act
    # Assert
    with pytest.raises(ValueError, match="non-missing"):
        ss.test_mannwhitneyu(x, y, return_as="dict", verbose=False)


@pytest.mark.parametrize("alternative", ["two-sided", "less", "greater"])
def test_mannwhitney_identical_pooled_values_match_exact_permutation(alternative):
    # Arrange
    x, y = [3.0] * 4, [3.0] * 6
    # Every allocation has U = n_x * n_y / 2, so each inclusive tail is 1.
    expected = (12.0, 1.0)
    # Act
    direct = ss.test_mannwhitneyu(x, y, alternative=alternative, verbose=False)
    dispatched = ss.run_test("mannwhitneyu", x, y, alternative=alternative)
    # Assert
    assert [
        (result["statistic"], result["pvalue"]) for result in (direct, dispatched)
    ] == [expected] * 2


def test_wilcoxon_rejects_unmatched_shapes_before_omitting_pairs():
    # Arrange
    x, y = [None], [1, 2]
    # Act
    # Assert
    with pytest.raises(ValueError, match="same shape"):
        ss.test_wilcoxon(x, y, return_as="dict", verbose=False)


def test_wilcoxon_rejects_samples_with_no_complete_pairs():
    # Arrange
    x, y = [1, None], [None, 2]
    # Act
    # Assert
    with pytest.raises(ValueError, match="without missing"):
        ss.test_wilcoxon(x, y, return_as="dict", verbose=False)
