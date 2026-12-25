"""The page can run every test it may recommend."""

import re
from pathlib import Path

import scitex_stats
from scitex_stats._recommend._decide import DECISION_RULES

TESTS_JS = Path(scitex_stats.__file__).parent / "_django/static/stats/js/tests-data.js"


def test_every_recommended_test_is_in_the_list_of_the_page():
    # Arrange
    listed = set(re.findall(r'name: "(\w+)"', TESTS_JS.read_text(encoding="utf-8")))
    # Act
    missing = {rule["primary"] for rule in DECISION_RULES} - listed
    # Assert
    assert missing == set()


# EOF
