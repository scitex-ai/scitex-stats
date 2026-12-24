"""The statistics rules work wherever scitex-stats is installed."""

import pytest

pytest.importorskip("scitex_dev.linter")

import scitex_stats  # noqa: E402
from scitex_stats._linter_plugin import get_plugin  # noqa: E402

RULES = get_plugin()["rules"]


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.id)
def test_rule_does_not_ask_for_the_umbrella_package(rule):
    # Arrange
    gate = rule.requires
    # Act
    skipped_somewhere = bool(gate)
    # Assert
    assert not skipped_somewhere


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.id)
def test_recommended_test_name_is_known_to_run_test(rule):
    # Arrange
    known = scitex_stats.available_tests()
    # Act
    name = rule.suggestion.split("run_test('")[1].split("'")[0]
    # Assert
    assert name in known
