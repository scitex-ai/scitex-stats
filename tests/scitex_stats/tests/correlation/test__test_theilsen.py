"""Theil-Sen by column names drops whole pairs when a value is missing.

Up to 1.3.0 ``data=`` dropped the missing values of each column on its own, so that the
values after the first gap were paired with the wrong ones.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import scitex_stats as ss

NAN = float("nan")
FIELDS = ["slope", "intercept", "low_slope", "high_slope"]


def _by_hand(x, y):
    pairs = [(a, b) for a, b in zip(x, y) if a == a and b == b]
    slopes = [
        (b2 - b1) / (a2 - a1)
        for i, (a1, b1) in enumerate(pairs)
        for a2, b2 in pairs[i + 1 :]
        if a2 != a1
    ]
    return float(np.median(slopes))


def test_smallest_case_of_the_audit():
    # Arrange
    frame = pd.DataFrame({"x": [1, 2, NAN, 4, 5, 6], "y": [1, NAN, 3, 4, 5, 60]})
    # Act
    result = ss.test_theilsen("x", "y", data=frame, verbose=False)
    # Assert: 1.3.0 gave 1.5
    assert result["slope"] == pytest.approx(6.4) == _by_hand(frame.x, frame.y)


@pytest.mark.parametrize("seed", range(10))
def test_by_columns_is_scipy_on_the_complete_pairs(seed):
    # Arrange
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame({"x": rng.normal(size=20), "y": rng.normal(size=20)})
    frame.loc[rng.choice(20, 3, replace=False), "x"] = NAN
    frame.loc[rng.choice(20, 2, replace=False), "y"] = NAN
    complete = frame.dropna()
    expected = stats.theilslopes(complete.y, complete.x, alpha=0.95)
    # Act
    result = ss.test_theilsen("x", "y", data=frame, verbose=False)
    # Assert
    assert [result[k] for k in FIELDS] == pytest.approx(list(expected))


def test_by_file_is_the_same_as_by_arrays(tmp_path):
    # Arrange
    frame = pd.DataFrame({"x": [1, 2, NAN, 4, 5, 6], "y": [1, NAN, 3, 4, 5, 60]})
    path = tmp_path / "pairs.csv"
    frame.to_csv(path, index=False)
    expected = ss.test_theilsen(frame.x, frame.y, verbose=False)
    # Act
    result = ss.test_theilsen("x", "y", data=str(path), verbose=False)
    # Assert
    assert [result[k] for k in FIELDS] == pytest.approx([expected[k] for k in FIELDS])
