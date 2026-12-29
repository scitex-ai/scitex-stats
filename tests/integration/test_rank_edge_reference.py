"""Independent checks for rank-test edge inputs through the public routes."""

import json

import pytest
from click.testing import CliRunner
from scipy import stats

import scitex_stats as ss
from scitex_stats._cli import main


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
    if route == "direct":
        result = ss.test_wilcoxon(x, y, return_as="dict", verbose=False)
    elif route == "dispatch":
        result = ss.run_test("wilcoxon", data=x, data2=y)
    else:
        path = tmp_path / "pairs.csv"
        path.write_text(
            "x,y\n"
            + "\n".join(f"{a},{b if b is not None else ''}" for a, b in zip(x, y))
        )
        response = CliRunner().invoke(
            main, ["tests", "execute", "wilcoxon", str(path), "--x", "x", "--y", "y"]
        )
        result = json.loads(response.stdout)
    # Assert
    assert (
        result["statistic"],
        result["pvalue"],
        result["effect_size"],
        result["n_pairs"],
    ) == (reference.statistic, reference.pvalue, 0.4, 4)


def test_mannwhitney_rejects_a_sample_with_only_missing_values():
    # Arrange
    x, y = [None, None], [1, 2]
    # Act
    # Assert
    with pytest.raises(ValueError, match="non-missing"):
        ss.test_mannwhitneyu(x, y, return_as="dict", verbose=False)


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
