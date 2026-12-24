"""Fisher's circular skewness and kurtosis, and the older origin-dependent ones, pinned.

``circular_skewness`` and ``circular_kurtosis`` keep the values they always had, because
analyses use them; the standard statistics have the suffix ``_fisher``.
"""

import numpy as np
import pytest

from scitex_stats.descriptive import (
    circular_concentration,
    circular_kurtosis,
    circular_kurtosis_fisher,
    circular_mean,
    circular_skewness,
    circular_skewness_fisher,
    describe_circular,
)

# Fisher (1993), Appendix B.13, set 1: compass directions in degrees of 100 termite mounds
# (Amitermes laurensis), as in fisherB13 of the R package "circular".
TERMITES = np.deg2rad([[
    161, 182, 179, 193, 164, 166, 144, 175, 163, 187, 177, 161, 170, 169, 144, 179, 175, 185,
    211, 176, 184, 149, 166, 173, 144, 174, 202, 170, 164, 160, 163, 218, 181, 161, 180, 218,
    18, 202, 152, 140, 244, 187, 203, 187, 180, 230, 190, 200, 194, 181, 192, 168, 164, 171,
    179, 166, 174, 164, 166, 257, 215, 208, 187, 212, 177, 186, 171, 196, 188, 188, 163, 201,
    204, 184, 218, 220, 178, 316, 161, 182, 180, 200, 211, 228, 168, 197, 202, 273, 158, 150,
    157, 182, 189, 174, 136, 202, 202, 167, 181, 193,
]])
# WaveMetrics, "Circular Moments Demo", first table: 16 dates as angles, with the printed
# rBar 0.228046 and Circular_Dispersion 8.75803 of Igor Pro.
# https://www.wavemetrics.com/products/igorpro/dataanalysis/statistics/tests/statistics_pxp8
IGOR_ANGLES = np.array(
    [[5.06708, 4.25635, 0.405367, 3.6483, 5.67514, 2.83757, 3.6483, 3.85098,
      1.62147, 1.82415, 5.26977, 3.44562, 0.810734, 5.67514, 2.63488, 3.6483]]
)
FISHER = [circular_skewness_fisher, circular_kurtosis_fisher]
OLD = [circular_skewness, circular_kurtosis]


def _sample(seed, n=12):
    rng = np.random.default_rng(seed)
    return rng.uniform(0, 2.5, (1, n)), rng.integers(1, 9, (1, n)).astype(float)


def _by_definition(angles, weights):
    """Fisher's two statistics from complex moments about the mean direction."""
    z = np.exp(1j * angles[0])
    first = np.average(z, weights=weights[0])
    r, centred = abs(first), z * np.exp(-1j * np.angle(first))
    second = np.average(centred**2, weights=weights[0])
    return second.imag / (1 - r) ** 1.5, (second.real - r**4) / (1 - r) ** 2


def test_published_skewness_of_fishers_termite_mounds():
    # Arrange: "sample mean direction .0489 (less pi), mean resultant length .8826, sample
    # skewness -1.3500", Dataset 2 in "An extension of sine-skewed circular distributions",
    # https://arxiv.org/abs/2402.09788, section with the data examples
    ones = np.ones_like(TERMITES)
    # Act
    values = [
        circular_mean(TERMITES, ones)[0] - np.pi,
        circular_concentration(TERMITES, ones)[0],
        circular_skewness_fisher(TERMITES, ones)[0],
    ]
    # Assert
    assert values == pytest.approx([0.0489, 0.8826, -1.35], abs=6e-5)


def test_kurtosis_from_igor_pros_printed_dispersion():
    # Arrange: dispersion = (1 - m) / (2 R^2) with m the mean of cos 2(angle - mean), and
    # R2 cos(T2 - 2 T1) = m. (The Skewness and Kurtosis on that page are not used: they
    # agree with m in the place of R2, not with the formula of Igor's own manual.)
    r, dispersion = 0.228046, 8.75803
    expected = (1 - 2 * r**2 * dispersion - r**4) / (1 - r) ** 2
    # Act
    value = circular_kurtosis_fisher(IGOR_ANGLES, np.ones_like(IGOR_ANGLES))[0]
    # Assert
    assert value == pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize("seed", range(5))
def test_definition_about_the_mean_direction(seed):
    # Arrange
    angles, weights = _sample(seed)
    # Act
    values = [f(angles, weights)[0] for f in FISHER]
    # Assert
    assert values == pytest.approx(_by_definition(angles, weights))


@pytest.mark.parametrize("function", FISHER)
@pytest.mark.parametrize("turn", [0.7, np.pi, -1.9])
def test_rotation_changes_nothing(function, turn):
    # Arrange
    angles, weights = _sample(1)
    # Act
    rotated = function(angles + turn, weights)
    # Assert
    assert rotated == pytest.approx(function(angles, weights))


def test_weights_are_counts():
    # Arrange
    angles, weights = _sample(2)
    repeated = np.repeat(angles, weights[0].astype(int), axis=1)
    # Act
    values = [f(angles, weights)[0] for f in FISHER]
    # Assert
    assert values == pytest.approx([f(repeated, np.ones_like(repeated))[0] for f in FISHER])


def test_a_symmetric_sample_has_no_skewness():
    # Arrange
    angles = 1.3 + np.array([[-0.8, -0.3, 0.0, 0.3, 0.8]])
    # Act
    value = circular_skewness_fisher(angles, np.ones_like(angles))[0]
    # Assert
    assert value == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize("function", FISHER)
def test_axes_and_kept_dimensions(function):
    # Arrange
    angles, weights = _sample(3)
    stacked = np.stack([angles[0], angles[0] + 1.0], axis=1)[None]
    w = np.stack([weights[0], weights[0]], axis=1)[None]
    # Act
    kept = function(stacked, w, dim=1, keepdims=True)
    # Assert
    assert (kept.shape, kept.ravel().tolist()) == (
        (1, 1, 2),
        pytest.approx([function(angles, weights)[0]] * 2),
    )


@pytest.mark.parametrize("function", FISHER)
def test_torch_gives_the_numpy_value(function):
    # Arrange
    torch = pytest.importorskip("torch")
    angles, weights = _sample(4)
    # Act
    value = function(torch.tensor(angles), torch.tensor(weights))
    # Assert
    assert value.numpy() == pytest.approx(function(angles, weights))


def test_describe_circular_computes_them_when_named():
    # Arrange
    angles, weights = _sample(5)
    names = ["circular_skewness_fisher", "circular_kurtosis_fisher"]
    # Act
    values, labels = describe_circular(angles, weights, funcs=names)
    # Assert
    assert (labels, values[0].tolist()) == (names, pytest.approx([f(angles, weights)[0] for f in FISHER]))


# --------------------------------------------- the older pair: pinned as it is


@pytest.mark.parametrize(
    "function, pinned", list(zip(OLD, [-0.19356854824686925, 0.3677189965146366]))
)
def test_old_values_are_pinned(function, pinned):
    # Arrange: five angles with weights; the numbers are the output of 1.3.0
    angles = np.array([[0.2, 0.9, 1.4, 2.5, 4.0]])
    weights = np.array([[1.0, 3.0, 2.0, 2.0, 1.0]])
    # Act
    value = function(angles, weights)[0]
    # Assert
    assert value == pytest.approx(pinned, rel=1e-12)


@pytest.mark.parametrize("seed", range(3))
def test_old_values_are_the_formula_of_the_docstring(seed):
    # Arrange
    angles, w = _sample(seed)
    c = [np.average(np.cos(p * angles[0]), weights=w[0]) for p in (1, 2)]
    s = [np.average(np.sin(p * angles[0]), weights=w[0]) for p in (1, 2)]
    rest = 1 - c[0] ** 2 - s[0] ** 2
    # Act
    values = [f(angles, w)[0] for f in OLD]
    # Assert
    assert values == pytest.approx(
        [(c[1] * s[0] - s[1] * c[0]) / rest**1.5, (c[1] * c[0] + s[1] * s[0]) / rest**2]
    )


@pytest.mark.parametrize("function", OLD)
def test_old_values_depend_on_the_origin_as_documented(function):
    # Arrange
    angles, weights = _sample(1)
    # Act
    difference = abs(function(angles + 0.7, weights) - function(angles, weights))[0]
    # Assert
    assert difference > 0.1


def test_describe_circular_all_is_still_the_four_older_ones():
    # Arrange
    angles, weights = _sample(5)
    # Act
    _, names = describe_circular(angles, weights, funcs="all")
    # Assert
    assert names == [
        "circular_mean",
        "circular_concentration",
        "circular_skewness",
        "circular_kurtosis",
    ]
