"""Small integers, booleans and half precision are calculated as float64.

NumPy keeps the type of its input: 10 - 12 is 254 in uint8, and a product or a square
runs over in the same way. The right values are written out here on Python floats; a
library given the same integers can run over itself.
"""

import functools
import math

import numpy as np
import pytest
from scipy import stats

from scitex_stats import descriptive, effect_sizes, posthoc, power_analysis, tests
from scitex_stats._provenance import InputIntegrityError, as_float
from scitex_stats.descriptive import nancumprod, nanprod
from scitex_stats.effect_sizes import cohens_d
from scitex_stats.power import power_ttest

# Two samples of each type; their differences do not fit into the type.
SAMPLES = {
    "bool": ([1, 0, 1, 1, 0, 1, 1], [0, 0, 1, 0, 1, 0, 0]),
    "int8": ([100, -90, 120, 5, -60, 77, 31], [-100, 80, -20, 9, 90, 12, -127]),
    "uint8": ([10, 12, 11, 200, 15, 90, 41], [12, 15, 14, 190, 19, 97, 13]),
    "int16": (
        [30000, -9, 32000, 5, -29999, 77, 31],
        [-30000, 8000, -20, 9, 9000, 12, -127],
    ),
    "uint16": (
        [10, 12, 11, 60000, 15, 90, 41],
        [12, 15, 14, 59000, 19, 97, 13],
    ),
    "int32": (
        [2**31 - 1, -(2**30), 46341, 7, -9, 10**9, 3],
        [-(2**31), 2**30 + 1, -46341, 5, 6, -2 * 10**9, 8],
    ),
    "uint32": (
        [10, 12, 11, 4 * 10**9, 15, 90, 41],
        [12, 15, 14, 3 * 10**9, 19, 97, 13],
    ),
    "int64": (
        [2**31 - 1, -(2**30), 46341, 7, -9, 10**9, 3],
        [-(2**31), 2**30 + 1, -46341, 5, 6, -2 * 10**9, 8],
    ),
    "float16": (
        [100.1, 98.7, 131.2, 77.3, 104.9, 90.6, 112.4],
        [93.3, 101.8, 120.6, 70.2, 99.9, 97.1, 100.3],
    ),
}


def _mean(values):
    return math.fsum(values) / len(values)


def _sd(values):
    m = _mean(values)
    return math.sqrt(math.fsum((v - m) ** 2 for v in values) / (len(values) - 1))


@pytest.fixture(params=sorted(SAMPLES))
def typed(request):
    """(x, y) of a type, and the same values as lists of Python floats."""
    x, y = (np.array(values, dtype=request.param) for values in SAMPLES[request.param])
    return x, y, [float(v) for v in x], [float(v) for v in y]


def test_paired_t_is_the_mean_difference_over_its_standard_error(typed):
    # Arrange
    x, y, fx, fy = typed
    d = [a - b for a, b in zip(fx, fy)]
    # Act
    result = tests.test_ttest_rel(x, y)
    # Assert
    assert result["statistic"] == pytest.approx(_mean(d) / _sd(d) * math.sqrt(len(d)))


def test_paired_d_is_the_mean_difference_over_its_sd(typed):
    # Arrange
    x, y, fx, fy = typed
    d = [a - b for a, b in zip(fx, fy)]
    # Act
    result = cohens_d(x, y, paired=True)
    # Assert
    assert result == pytest.approx(_mean(d) / _sd(d))


def test_one_sample_d_is_the_distance_from_the_reference_over_the_sd(typed):
    # Arrange
    x, _, fx, _ = typed
    # Act
    result = tests.test_ttest_1samp(x, popmean=100)
    # Assert
    assert result["effect_size"] == pytest.approx((_mean(fx) - 100) / _sd(fx))


def test_wilcoxon_effect_size_is_the_balance_of_the_signed_ranks(typed):
    # Arrange
    x, y, fx, fy = typed
    d = [a - b for a, b in zip(fx, fy) if a != b]
    ranks = [
        sum(abs(o) < abs(v) for o in d) + (sum(abs(o) == abs(v) for o in d) + 1) / 2
        for v in d
    ]
    signed = sum(r if v > 0 else -r for r, v in zip(ranks, d))
    # Act
    result = tests.test_wilcoxon(x, y)
    # Assert
    assert result["effect_size"] == pytest.approx(signed / sum(ranks))


def test_kendall_counts_the_concordant_and_the_discordant_pairs(typed):
    # Arrange
    x, y, fx, fy = typed
    pairs = [
        (fx[i] - fx[j]) * (fy[i] - fy[j]) for i in range(len(fx)) for j in range(i)
    ]
    # Act
    result = tests.test_kendall(x, y)
    # Assert
    assert (result["n_concordant"], result["n_discordant"]) == (
        sum(p > 0 for p in pairs),
        sum(p < 0 for p in pairs),
    )


def test_shapiro_w_is_that_of_the_float_values(typed):
    # Arrange
    x, _, fx, _ = typed
    # Act
    result = tests.test_shapiro(x)
    # Assert
    assert result["statistic"] == pytest.approx(stats.shapiro(fx).statistic)


def test_anova_judges_normality_on_the_float_values():
    # Arrange
    groups = [np.array([60, 90, 120, 150, 180, 210, 135], "uint8") + k for k in (0, 5, 9)]
    # Act
    result = tests.test_anova(groups)
    # Assert
    assert result["assumptions_met"]


def test_nanprod_is_the_product_of_the_float_values(typed):
    # Arrange
    x, _, fx, _ = typed
    # Act
    result = nanprod(x)
    # Assert
    assert float(result) == pytest.approx(math.prod(fx))


def test_nancumprod_ends_with_the_product_of_the_float_values(typed):
    # Arrange
    x, _, fx, _ = typed
    # Act
    result = nancumprod(x)
    # Assert
    assert float(result[-1]) == pytest.approx(math.prod(fx))


def test_nanprod_of_an_integer_tensor_is_the_product_of_the_float_values():
    # Arrange
    torch = pytest.importorskip("torch")
    x = torch.tensor([10**9, 10**9, 10**9])
    # Act
    result = nanprod(x)
    # Assert
    assert float(result) == pytest.approx(1e27)


def test_nancumprod_of_an_integer_tensor_ends_with_the_product():
    # Arrange
    torch = pytest.importorskip("torch")
    x = torch.tensor([10**9, 10**9, 10**9])
    # Act
    result = nancumprod(x)
    # Assert
    assert float(result[-1]) == pytest.approx(1e27)


OF_MANY_VALUES = [
    "kurtosis", "mean", "nankurtosis", "nanmean", "nanskewness", "nanstd", "nansum",
    "nanvar", "nanzscore", "skewness", "std", "var", "zscore",
]


def _many_values():
    """20 000 values around 100: their sum and their squares end beyond 65504."""
    return np.random.default_rng(0).normal(100, 15, 20_000).astype("float16")


@pytest.mark.parametrize("name", OF_MANY_VALUES)
def test_many_values_of_half_precision_do_not_run_over(name):
    # Arrange
    x, function = _many_values(), getattr(descriptive, name)
    # Act
    result = function(x)
    # Assert
    assert result == pytest.approx(function(x.astype(float)), rel=1e-9)


@pytest.mark.parametrize("name", OF_MANY_VALUES)
def test_a_tensor_of_half_precision_does_not_run_over(name):
    # Arrange
    torch = pytest.importorskip("torch")
    x, function = torch.from_numpy(_many_values()), getattr(descriptive, name)
    # Act
    result = function(x)
    # Assert
    assert torch.allclose(result, function(x.to(torch.float64)), rtol=1e-9)


@functools.lru_cache(maxsize=1)
def _two_columns_of_single_precision():
    """2 000 000 rows around 100 in two columns: down a column NumPy adds one by one."""
    values = np.random.default_rng(0).normal(100, 1, (2_000_000, 2)).astype("float32")
    values.setflags(write=False)
    return values


@pytest.mark.parametrize("name", OF_MANY_VALUES)
def test_many_rows_of_single_precision_are_calculated_in_float64(name):
    # Arrange
    x, function = _two_columns_of_single_precision(), getattr(descriptive, name)
    # Act
    result = function(x, axis=0)
    # Assert
    assert np.allclose(result, function(x.astype(float), axis=0), rtol=1e-9, atol=0)


def _exact_mean_and_population_sd(values):
    """By exact sums, not by the package."""
    values = [float(v) for v in values]
    mean = math.fsum(values) / len(values)
    return mean, math.sqrt(math.fsum((v - mean) ** 2 for v in values) / len(values))


def test_the_mean_of_many_rows_is_the_exact_one():
    # Arrange
    x = _two_columns_of_single_precision()
    exact = math.fsum(x[:, 0].tolist()) / len(x)
    # Act
    result = descriptive.mean(x, axis=0)[0]
    # Assert
    assert result == pytest.approx(exact, rel=1e-12)


def test_the_sd_of_many_values_of_half_precision_is_the_exact_one():
    # Arrange
    x = _many_values()
    # Act
    result = descriptive.std(x)
    # Assert
    assert result == pytest.approx(_exact_mean_and_population_sd(x)[1], rel=1e-9)


@pytest.mark.parametrize("dtype", ["uint8", "int64", "bool"])
def test_the_running_sum_of_whole_numbers_stays_a_whole_number(dtype):
    # Arrange
    x = np.array([1, 0, 1], dtype=dtype)
    # Act
    result = descriptive.nancumsum(x)
    # Assert
    assert result.dtype.kind in "iu"


@pytest.mark.parametrize("dtype", ["uint8", "int64", "bool"])
def test_the_sum_of_whole_numbers_stays_a_whole_number(dtype):
    # Arrange
    x = np.array([1, 0, 1], dtype=dtype)
    # Act
    result = descriptive.nansum(x)
    # Assert
    assert result.dtype.kind in "iu"


CIRCULAR = [
    "circular_concentration",
    "circular_kurtosis",
    "circular_kurtosis_fisher",
    "circular_mean",
    "circular_skewness",
    "circular_skewness_fisher",
]


@pytest.mark.parametrize("dtype", ["int8", "uint8", "int16", "uint16", "int32", "float16"])
@pytest.mark.parametrize("name", CIRCULAR)
def test_a_circular_statistic_is_that_of_the_float_values(name, dtype):
    """NumPy gives the cosine of an int8 in half precision, whose sums end at 65504."""
    # Arrange
    angles = np.tile(np.arange(7), 100).reshape(1, 1, -1)
    values = np.tile([120, 90, 127, 3, 60, 77, 31], 100).reshape(1, 1, -1)
    function = getattr(descriptive, name)
    expected = function(angles.astype(float), values.astype(float)).item()
    # Act
    result = function(angles.astype(dtype), values.astype(dtype)).item()
    # Assert
    assert result == pytest.approx(expected, rel=1e-9)


def test_the_circular_concentration_is_the_length_of_the_mean_vector():
    # Arrange
    angles, values = [0, 1, 2, 3, 4, 5, 6] * 100, [120, 90, 127, 3, 60, 77, 31] * 100
    x = math.fsum(v * math.cos(a) for a, v in zip(angles, values)) / sum(values)
    y = math.fsum(v * math.sin(a) for a, v in zip(angles, values)) / sum(values)
    as_int8 = [np.array([[data]], dtype="int8") for data in (angles, values)]
    # Act
    result = descriptive.circular_concentration(*as_int8)
    # Assert
    assert result.item() == pytest.approx(math.hypot(x, y))


@pytest.mark.parametrize("dtype", ["int8", "uint8", "int16", "int32"])
def test_power_of_a_t_test_takes_sample_sizes_of_a_small_type(dtype):
    # Arrange
    n1, n2 = np.array([100, 110], dtype=dtype)
    ncp, t = 0.2 * math.sqrt(100 * 110 / 210), stats.t.ppf(0.975, 208)
    # Act
    result = power_ttest(0.2, n1=n1, n2=n2)
    # Assert
    assert result == pytest.approx(
        stats.nct.sf(t, 208, ncp) + stats.nct.cdf(-t, 208, ncp)
    )


@pytest.mark.parametrize("dtype", ["int8", "uint8", "int16", "int32"])
def test_power_of_an_anova_takes_a_sample_size_of_a_small_type(dtype):
    # Arrange
    n = np.array([100], dtype=dtype)[0]
    critical = stats.f.isf(0.05, 3, 396)
    # Act
    result = power_analysis("anova", effect_size=0.2, n=n, n_groups=4)
    # Assert
    assert result["power"] == pytest.approx(stats.ncf.sf(critical, 3, 396, 0.04 * 400))


@pytest.mark.parametrize("dtype", ["int8", "uint8", "int16", "int32"])
def test_power_of_a_correlation_takes_a_sample_size_of_a_small_type(dtype):
    # Arrange
    n = np.array([100], dtype=dtype)[0]
    shift, z = math.atanh(0.2) * math.sqrt(97), stats.norm.isf(0.025)
    # Act
    result = power_analysis("correlation", effect_size=0.2, n=n)
    # Assert
    assert result["power"] == pytest.approx(
        stats.norm.sf(z - shift) + stats.norm.cdf(-z - shift)
    )


def _matrix(x, y):
    return np.column_stack([x, y, x[::-1]])


def _two_rows(values, dtype=None):
    """The circular functions take one series in each row."""
    return np.stack([values, values[::-1]]).astype(dtype or values.dtype)


def _table(x, y):
    return np.array([[12, 5], [3, 9]]).astype(x.dtype)


#: Every public function that takes a sample, a matrix or a table of counts.
CALLS = {
    "test_anova": lambda f, x, y: f([x, y]),
    "test_welch_anova": lambda f, x, y: f([x, y]),
    "test_anova_2way": lambda f, x, y: f(
        np.concatenate([x, y]), factor_a=["a", "b"] * 7, factor_b=list("cccddddccccddd")
    ),
    "test_anova_rm": lambda f, x, y: f(_matrix(x, y)),
    "test_brunner_munzel": lambda f, x, y: f(x, y),
    "test_chi2": lambda f, x, y: f(_table(x, y)),
    "test_cochran_q": lambda f, x, y: f((_matrix(x, y) > np.median(x)).astype(x.dtype)),
    "test_fisher": lambda f, x, y: f(_table(x, y)),
    "test_friedman": lambda f, x, y: f(_matrix(x, y)),
    "test_icc": lambda f, x, y: f(_matrix(x, y)),
    "test_kendall": lambda f, x, y: f(x, y),
    "test_kendalls_w": lambda f, x, y: f(_matrix(x, y)),
    "test_kruskal": lambda f, x, y: f([x, y]),
    "test_ks_1samp": lambda f, x, y: f(x, args=(50, 100)),
    "test_ks_2samp": lambda f, x, y: f(x, y),
    "test_mannwhitneyu": lambda f, x, y: f(x, y),
    "test_mcnemar": lambda f, x, y: f(_table(x, y)),
    "test_normality": lambda f, x, y: f(x, y, warn=False),
    "test_pearson": lambda f, x, y: f(x, y),
    "test_shapiro": lambda f, x, y: f(x),
    "test_spearman": lambda f, x, y: f(x, y),
    "test_theilsen": lambda f, x, y: f(x, y),
    "test_ttest_1samp": lambda f, x, y: f(x, popmean=100),
    "test_ttest_ind": lambda f, x, y: f(x, y),
    "test_ttest_rel": lambda f, x, y: f(x, y),
    "test_wilcoxon": lambda f, x, y: f(x, y),
    "cliffs_delta": lambda f, x, y: f(x, y),
    "cohens_d": lambda f, x, y: f(x, y, paired=True),
    "effect_size": lambda f, x, y: f(x, y),
    "epsilon_squared": lambda f, x, y: f([x, y]),
    "eta_squared": lambda f, x, y: f([x, y]),
    "prob_superiority": lambda f, x, y: f(x, y),
}
CALLS |= {
    name: lambda f, x, y: f(x)
    for name in descriptive.__all__
    if "circular" not in name
}
CALLS |= {
    name: lambda f, x, y: f(_two_rows(x) % 7, _two_rows(np.abs(y.astype(float)) % 97, x.dtype))
    for name in descriptive.__all__
    if "circular" in name
}
CALLS |= {
    "quantile": lambda f, x, y: f(x, 0.3),
    "nanquantile": lambda f, x, y: f(x, 0.3),
    "posthoc_dunnett": lambda f, x, y: f(x, [y, x[::-1]], return_as="list"),
    "posthoc_games_howell": lambda f, x, y: f([x, y, x[1:]], return_as="list"),
    "posthoc_test": lambda f, x, y: f([x, y, x[1:]], method="dunn"),
    "posthoc_tukey": lambda f, x, y: f([x, y, x[1:]], return_as="list"),
    "run_posthoc": lambda f, x, y: f([x, y, x[1:]], "anova"),
}
#: Those that have no sample to convert, each with the reason.
WITHOUT_A_SAMPLE = {
    "select_posthoc": "names a procedure from the design",
    "verify_non_leakage": "looks at the shape of the data",
    "interpret_cliffs_delta": "names the size of one finished number",
    "interpret_cohens_d": "names the size of one finished number",
    "interpret_epsilon_squared": "names the size of one finished number",
    "interpret_eta_squared": "names the size of one finished number",
    "interpret_prob_superiority": "names the size of one finished number",
}
#: Pairs left out, each with the reason.
WITHOUT_A_MEANING = {
    (name, "bool"): "a table of counts holds more than 0 and 1"
    for name in ("test_chi2", "test_fisher", "test_mcnemar")
}
CALLS = {n: call for n, call in CALLS.items() if n not in WITHOUT_A_SAMPLE}


def _numbers(result, path=""):
    """Every number of a result, however deep it lies, by its place."""
    if isinstance(result, (bool, np.bool_, int, float, np.number)):
        return {path: float(result)}
    if isinstance(result, dict):
        items = result.items()
    elif isinstance(result, (list, tuple, np.ndarray)):
        items = enumerate(result)
    else:
        return {}
    return {k: v for key, r in items for k, v in _numbers(r, f"{path}/{key}").items()}


def test_every_public_function_is_compared_or_named_with_a_reason():
    """A new function belongs into CALLS, or with its reason into WITHOUT_A_SAMPLE."""
    # Arrange
    public = {name for name in tests.__all__ if name.startswith("test_")}
    # Act
    public |= {*effect_sizes.__all__, *descriptive.__all__, *posthoc.__all__}
    # Assert
    assert public == set(CALLS) | set(WITHOUT_A_SAMPLE)


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize(
    "name, dtype",
    [(n, t) for n in sorted(CALLS) for t in SAMPLES if (n, t) not in WITHOUT_A_MEANING],
)
def test_the_type_of_the_input_changes_no_number(name, dtype):
    # Arrange
    x, y = (np.array(values, dtype=dtype) for values in SAMPLES[dtype])
    fx, fy = x.tolist(), y.tolist()
    homes = (tests, effect_sizes, descriptive, posthoc)
    function = next(getattr(home, name) for home in homes if hasattr(home, name))
    expected = _numbers(CALLS[name](function, np.array(fx, float), np.array(fy, float)))
    # Act
    result = _numbers(CALLS[name](function, x, y))
    # Assert
    assert result and result == pytest.approx(expected, nan_ok=True)


def test_text_is_refused_and_not_read_as_numbers():
    # Arrange
    values = ["1", "2"]
    # Act
    call = lambda: as_float(values)  # noqa: E731
    # Assert
    with pytest.raises(InputIntegrityError, match="non-numeric"):
        call()
