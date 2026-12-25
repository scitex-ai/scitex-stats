"""``axis=None`` is the whole table, for every descriptive function; a list of axes is a tuple.

Up to 1.7.0 skewness and kurtosis took the z-scores of each row and averaged those over
the whole table: -0.055 instead of 0.982. The standard deviation of a tensor came back
per row. The expected values are those of SciPy and NumPy.
"""

import numpy as np
import pytest
import scipy.stats as ss

import scitex_stats.descriptive as d

TABLE = np.random.default_rng(0).normal(size=(3, 8)) * [[1], [5], [20]] + [[0], [10], [50]]

WHOLE = {
    "mean": np.mean(TABLE),
    "std": np.std(TABLE),
    "var": np.var(TABLE),
    "skewness": ss.skew(TABLE, axis=None),
    "kurtosis": ss.kurtosis(TABLE, axis=None),
    "nanmean": np.mean(TABLE),
    "nanstd": np.std(TABLE),
    "nanvar": np.var(TABLE),
    "nanskewness": ss.skew(TABLE, axis=None),
    "nankurtosis": ss.kurtosis(TABLE, axis=None),
    "nansum": np.sum(TABLE),
    "nanprod": np.prod(TABLE),
    "nanmax": np.max(TABLE),
    "nanmin": np.min(TABLE),
    "nancount": TABLE.size,
    "nanq25": np.quantile(TABLE, 0.25),
    "q75": np.quantile(TABLE, 0.75),
}
# A tensor is divided by n - 1 in these, as their documentation says.
DIVIDED_BY_N_MINUS_1 = {"std", "var", "skewness", "kurtosis"}


@pytest.mark.parametrize("axis", [None, (0, 1), [0, 1]], ids=str)
@pytest.mark.parametrize("name", WHOLE)
def test_the_whole_table_as_scipy_and_numpy_have_it(name, axis):
    # Arrange
    function = getattr(d, name)
    # Act
    value = function(TABLE, axis=axis)
    # Assert
    assert value == pytest.approx(WHOLE[name], rel=1e-9)


@pytest.mark.parametrize("name", sorted(set(WHOLE) - DIVIDED_BY_N_MINUS_1))
def test_the_whole_tensor_as_scipy_and_numpy_have_it(name):
    # Arrange
    torch = pytest.importorskip("torch")
    # Act
    value = getattr(d, name)(torch.from_numpy(TABLE), axis=None)
    # Assert
    assert value.tolist() == pytest.approx(WHOLE[name], rel=1e-9)


def test_the_skewness_of_a_whole_tensor_differs_by_the_documented_factor():
    # Arrange
    torch = pytest.importorskip("torch")
    n = TABLE.size
    # Act
    value = d.skewness(torch.from_numpy(TABLE), axis=None)
    # Assert
    assert float(value) == pytest.approx(WHOLE["skewness"] * ((n - 1) / n) ** 1.5)


@pytest.mark.parametrize("name", ["nancumsum", "nancumprod"])
def test_a_running_total_over_a_whole_tensor_is_that_of_the_table(name):
    # Arrange
    torch = pytest.importorskip("torch")
    # Act
    running = getattr(d, name)(torch.from_numpy(TABLE), axis=None)
    # Assert
    assert running.tolist() == pytest.approx(getattr(np, name)(TABLE).tolist())


@pytest.mark.parametrize("axis", [None, 0, -1, [0, 1]], ids=str)
@pytest.mark.parametrize("name", ["zscore", "nanzscore"])
def test_z_scores_have_the_shape_of_the_table_without_keepdims(name, axis):
    # Arrange
    function = getattr(d, name)
    # Act
    scores = function(TABLE, axis=axis, keepdims=False)
    # Assert
    assert scores.shape == TABLE.shape


def test_describe_over_the_whole_table_gives_one_value_each():
    # Arrange
    names = ["mean", "std", "skewness", "kurtosis"]
    # Act
    values, _ = d.describe(TABLE, axis=None, funcs=names)
    # Assert
    assert np.ravel(values).tolist() == pytest.approx([WHOLE[n] for n in names])


CIRCULAR = [
    "circular_mean",
    "circular_concentration",
    "circular_skewness",
    "circular_kurtosis",
    "circular_skewness_fisher",
    "circular_kurtosis_fisher",
]
ANGLES = np.random.default_rng(1).uniform(0, 3, (3, 8))
WEIGHTS = np.random.default_rng(2).uniform(1, 5, (3, 8))


@pytest.mark.parametrize("kind", ["array", "tensor"])
@pytest.mark.parametrize("axis", [None, (0, 1), [0, 1]], ids=str)
@pytest.mark.parametrize("name", CIRCULAR)
def test_a_circular_value_of_the_whole_table_is_that_of_one_long_row(name, axis, kind):
    # Arrange
    make = np.asarray if kind == "array" else pytest.importorskip("torch").from_numpy
    function = getattr(d, name)
    row = function(ANGLES.reshape(1, -1), WEIGHTS.reshape(1, -1), axis=-1)
    # Act
    whole = function(make(ANGLES), make(WEIGHTS), axis=axis)
    # Assert
    assert np.asarray(whole).tolist() == pytest.approx(row[0])


def test_the_circular_mean_of_the_whole_table_follows_its_formula():
    # Arrange
    expected = np.angle(np.sum(WEIGHTS * np.exp(1j * ANGLES)))
    # Act
    value = d.circular_mean(ANGLES, WEIGHTS, axis=None)
    # Assert
    assert float(value) == pytest.approx(expected)
