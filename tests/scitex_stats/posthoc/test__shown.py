#!/usr/bin/env python3
# File: tests/scitex_stats/posthoc/test__shown.py
"""Which pairs a figure and a report show, and what they say about them."""

from __future__ import annotations

import pytest

from scitex_stats.posthoc._shown import bracket_note, bracket_pairs, compare_pairs

APART = [
    [1.0, 2.0, 3.0, 4.0, 5.0],
    [11.0, 12.5, 13.0, 14.0, 15.0],
    [31.0, 32.0, 33.5, 34.0, 35.0],
]
ALIKE = [[1.0, 2.0, 3.0, 4.0], [1.5, 2.5, 2.0, 4.0], [1.0, 2.5, 3.5, 3.0]]


@pytest.mark.parametrize("test", ["anova", "welch_anova", "kruskal"])
def test_paired_data_are_not_compared_as_independent(test):
    # Arrange
    design = "within"
    # Act
    compared = compare_pairs(APART, test, design=design)
    # Assert
    assert (compared["ran"], bracket_pairs(compared)) == (False, [])


@pytest.mark.parametrize(
    "test, design, method",
    [
        ("anova", "between", "games_howell"),
        ("welch_anova", "between", "games_howell"),
        ("kruskal", "between", "dunn"),
        ("friedman", "within", "nemenyi"),
        ("anova_rm", "within", "paired_t"),
    ],
)
def test_the_comparison_fits_the_test(test, design, method):
    # Arrange
    groups = APART
    # Act
    compared = compare_pairs(groups, test, design=design)
    # Assert
    assert compared["method"] == method


def test_two_groups_with_the_same_name_keep_their_places():
    # Arrange
    compared = compare_pairs(APART, "anova", group_names=["A", "A", "B"])
    # Act
    pairs = [(pair["i"], pair["j"]) for pair in bracket_pairs(compared)]
    # Assert
    assert pairs == [(0, 1), (0, 2), (1, 2)]


@pytest.mark.parametrize(
    "groups, test, design, options, note",
    [
        (
            APART,
            "anova",
            "between",
            {},
            "Brackets: significant pairs (Games–Howell, α = .05).",
        ),
        (
            APART,
            "anova_rm",
            "within",
            {},
            "Brackets: significant pairs (Pairwise paired t-tests, Holm-adjusted, α = .05).",
        ),
        (
            ALIKE,
            "kruskal",
            "between",
            {},
            "No brackets: Kruskal–Wallis test is not significant, so pairs were not compared.",
        ),
        (
            ALIKE,
            "kruskal",
            "between",
            {"when": "always"},
            "No brackets: no pair is significant (Dunn's test, Holm-adjusted, α = .05).",
        ),
        (
            APART,
            "anova",
            "within",
            {},
            "No brackets: The data are paired and this test takes the groups as independent, so the pairs are not compared.",
        ),
    ],
)
def test_the_note_names_the_comparison_or_the_reason(
    groups, test, design, options, note
):
    # Arrange
    compared = compare_pairs(groups, test, design=design, **options)
    # Act
    said = bracket_note(compared)
    # Assert
    assert said == note


def test_the_note_counts_pairs_that_could_not_be_tested():
    # Arrange
    groups = [[1.0, 1.0, 1.0], [2.0, 2.0, 2.0], [5.0, 6.0, 7.0]]
    compared = compare_pairs(groups, "anova")
    # Act
    said = bracket_note(compared)
    # Assert
    assert said.endswith("No variation to test against, so not tested: 1 of the pairs.")



@pytest.mark.parametrize(
    "alpha, shown", [(0.05, "α = .05)."), (0.001, "α = .001)."), (0.025, "α = .025).")]
)
def test_the_note_names_the_level_with_the_digits_it_has(alpha, shown):
    # Arrange
    compared = compare_pairs(APART, "anova", alpha=alpha)
    # Act
    said = bracket_note(compared)
    # Assert
    assert said.endswith(shown)

# EOF
