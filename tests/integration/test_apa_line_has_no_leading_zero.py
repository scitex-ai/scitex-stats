"""The APA line drops the zero before the point for values that cannot exceed 1 (APA 7, 6.36).

Up to 1.7.0 ``format_results(style="apa")`` printed "p = 0.028" and "r = 0.45", which
the package's own ``validate_apa`` reports as a mistake.
"""

import pytest

import scitex_stats
from scitex_stats.auto import format_test_line


def line(style, test, effect=None):
    return format_test_line(test, effects=[effect] if effect else None, style=style)


@pytest.mark.parametrize(
    "p, shown",
    [(0.028, "= .028"), (0.0004, "< .001"), (0.9999, "> .999")],
)
def test_p_has_no_leading_zero_in_apa(p, shown):
    # Arrange
    test = {"test_name": "ttest_ind", "p_raw": p}
    # Act
    text = line("apa_html", test)
    # Assert
    assert text == f"<i>p</i> {shown}"


@pytest.mark.parametrize(
    "name, value, low, high, shown",
    [
        ("effect_size_r", -0.45, -0.7, 0.1, "= -.45, 95% CI [-.70, .10]"),
        ("cliffs_delta", 1.0, 0.5, 1.0, "= 1.00, 95% CI [.50, 1.00]"),
        ("eta_squared", 0.06, 0.0, 0.2, "= .06, 95% CI [.00, .20]"),
        ("cohens_d_ind", 0.72, -0.02, 1.46, "= 0.72, 95% CI [-0.02, 1.46]"),
        ("odds_ratio", 0.5, 0.2, 1.3, "= 0.50, 95% CI [0.20, 1.30]"),
    ],
)
def test_only_effect_sizes_that_cannot_exceed_one_lose_the_zero(name, value, low, high, shown):
    # Arrange
    effect = dict(name=name, value=value, ci_lower=low, ci_upper=high, ci_level=0.95)
    # Act
    text = line("apa_html", {"test_name": "x"}, effect)
    # Assert
    assert text.endswith(shown)


@pytest.mark.parametrize("name, shown", [("pearson", "= .45"), ("ttest_ind", "= 0.45")])
def test_a_correlation_loses_the_zero_and_a_t_value_keeps_it(name, shown):
    # Arrange
    test = {"test_name": name, "stat": 0.45}
    # Act
    text = line("apa_latex", test)
    # Assert
    assert text.endswith(shown)


@pytest.mark.parametrize("style", ["plain", "nature_html", "cell_html", "elsevier_html"])
def test_the_other_styles_keep_the_zero(style):
    # Arrange
    test = {"test_name": "ttest_ind", "p_raw": 0.028}
    # Act
    text = line(style, test)
    # Assert
    assert text.endswith("= 0.028")


@pytest.mark.parametrize("df, shown", [(28, "(28)"), (28.0, "(28)"), (8.214, "(8.21)")])
def test_whole_degrees_of_freedom_are_printed_whole(df, shown):
    # Arrange
    test = {"test_name": "ttest_ind", "stat": 2.31, "df": df}
    # Act
    text = line("plain", test)
    # Assert
    assert text == f"t{shown} = 2.31"


# These give no single test statistic with a symbol of its own.
WITHOUT_SYMBOL = {"normality", "result_to_stats", "icc", "theilsen"}
OWN_TESTS = sorted(
    name[len("test_"):]
    for name in dir(scitex_stats)
    if name.startswith("test_") and callable(getattr(scitex_stats, name))
)


@pytest.mark.parametrize("name", [n for n in OWN_TESTS if n not in WITHOUT_SYMBOL])
def test_the_names_of_our_own_tests_have_a_symbol(name):
    # Arrange
    test = {"test_name": name, "stat": 0.45}
    # Act
    text = line("plain", test)
    # Assert
    assert not text.startswith("stat")
