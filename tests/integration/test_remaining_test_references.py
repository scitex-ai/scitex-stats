"""Independent numerical checks for direct CLI operations."""

import json

import numpy as np
import pytest
from click.testing import CliRunner
from scipy import stats
from statsmodels.stats.contingency_tables import cochrans_q

import scitex_stats as ss
from scitex_stats._cli import main

from .test_anova_2way_reference import COFFEE, COFFEE_F


def _cli(operation, body):
    args = ["tests", operation, "--body", json.dumps(body)]
    result = CliRunner().invoke(main, args)
    if result.exit_code:
        raise ValueError(result.output)
    return json.loads(result.stdout)


def test_factorial_cli_matches_navarros_unbalanced_example():
    # Arrange
    body = {
        "values": COFFEE.babble.tolist(),
        "factor_a": COFFEE.sugar.tolist(),
        "factor_b": COFFEE.milk.tolist(),
    }
    # Act
    results = _cli("execute-factorial-anovas", body)
    # Assert
    assert [row["statistic"] for row in results] == pytest.approx(COFFEE_F, abs=5.1e-5)


def test_cochran_q_matches_statsmodels_for_informative_pairs():
    # Arrange
    data = [[1, 0, 0], [1, 1, 0], [1, 0, 0], [1, 0, 1]]
    ref = cochrans_q(data)
    # Act
    direct = ss.test_cochran_q(data)
    cli = _cli("execute-repeated-measures", {"test": "cochran_q", "matrix": data})
    # Assert
    assert [(r["statistic"], r["pvalue"], r["effect_size"]) for r in (direct, cli)] == [
        pytest.approx((ref.statistic, ref.pvalue, ref.statistic / 8))
    ] * 2


def test_cochran_q_reports_undefined_without_discordant_subjects():
    # Arrange
    data = [[1, 1, 1], [0, 0, 0], [1, 1, 1]]
    with np.errstate(invalid="ignore"):
        ref = cochrans_q(data)
    # Act
    direct = ss.test_cochran_q(data)
    cli = _cli("execute-repeated-measures", {"test": "cochran_q", "matrix": data})
    # Assert
    assert (
        np.isnan(ref.statistic)
        and np.isnan(ref.pvalue)
        and all(
            (r["statistic"], r["pvalue"], r["effect_size"]) == (None, None, None)
            and r["undefined"]
            for r in (direct, cli)
        )
    )


def test_normality_batch_matches_scipy_for_small_tied_samples():
    # Arrange
    samples = [[0, 0, 1], [1, 2, 3, 4, 5]]
    expected = [stats.shapiro(sample) for sample in samples]
    # Act
    direct = ss.test_normality(*samples, warn=False)
    cli = _cli("execute-normality-checks", {"samples": samples})
    # Assert
    assert all(
        [(r["statistic"], r["pvalue"], r["normal"]) for r in out["results"]]
        == [pytest.approx((stat, p, p >= 0.05)) for stat, p in expected]
        and out["all_normal"] == all(p >= 0.05 for _, p in expected)
        for out in (direct, cli)
    )


def test_normality_batch_rejects_an_empty_sample_list():
    # Arrange
    run = ss.test_normality
    # Act
    # Assert
    with pytest.raises(ValueError, match="at least one sample"):
        run()


def test_theil_sen_matches_scipy_with_tied_predictors_and_outlier():
    # Arrange
    x, y = [1, 1, 2, 3, 4], [1, 2, 4, 5, 40]
    expected = stats.theilslopes(y, x)
    keys = ("slope", "intercept", "low_slope", "high_slope")
    # Act
    direct = ss.test_theilsen(x, y, verbose=False)
    cli = _cli("execute-robust-regressions", {"x": x, "y": y})
    # Assert
    assert [tuple(r[key] for key in keys) for r in (direct, cli)] == [
        pytest.approx(tuple(expected))
    ] * 2


def test_theil_sen_rejects_unequal_arrays_before_masking():
    # Arrange
    x, y = [1, 2, 3], [None]
    # Act
    # Assert
    with pytest.raises(ValueError, match="equal length"):
        ss.test_theilsen(x, y, verbose=False)
