"""Standalone Stats JSON reader contracts."""

import json

import pytest

from scitex_stats import Stats, load_stats


def test_empty_stats_json_loads_without_bundle_metadata(tmp_path):
    # Arrange
    path = tmp_path / "analysis.JSON"
    path.write_text(Stats().to_json(), encoding="utf-8")
    # Act
    loaded = load_stats(path)
    # Assert
    assert loaded == {"comparisons": [], "metadata": {}}


@pytest.mark.parametrize(
    "body",
    [
        {"pvalue": 0.04},
        {"analyses": [{}]},
        {"analyses": [{"method": {}, "results": {}, "inputs": None}]},
        {"analyses": [{"method": {}, "results": {"effect_size": None}}]},
    ],
)
def test_standalone_loader_rejects_json_without_valid_analyses(tmp_path, body):
    # Arrange
    path = tmp_path / "unrelated.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    # Act
    error = pytest.raises(ValueError, match="expected a Stats JSON object")
    # Assert
    with error:
        load_stats(path)
