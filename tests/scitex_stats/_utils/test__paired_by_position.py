"""Paired Series cut from one long table share no label: they are paired by position.

``test_ttest_rel(df[df.cond == "pre"].v, df[df.cond == "post"].v)`` has always paired
the first value with the first. The numbers below are those of version 1.7.1.
"""

import warnings

import numpy as np
import pandas as pd
import pytest

import scitex_stats as ss
from scitex_stats.descriptive import bootstrap_ci
from scitex_stats.effect_sizes import cohens_d
from scitex_stats.reporting._pdf import build_report

LONG = pd.DataFrame(
    {
        "cond": ["pre", "mid", "post"] * 6,
        "v": [9.1, 9.9, 10.4, 11.2, 11.0, 12.9, 8.3, 9.4, 9.0]
        + [12.5, 13.1, 13.3, 10.2, 10.9, 12.2, 9.7, 9.5, 10.1],
        "yes": [0, 1, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 1, 0],
    }
)


def _cut(column="v"):
    return [LONG[LONG.cond == name][column] for name in ("pre", "mid", "post")]


PRE, MID, POST = _cut()
WAYS = r"a subject column.*\.to_numpy\(\)"


def _difference(x, y):
    return float(np.mean(x) - np.mean(y))


def _find_p(node):
    """Every p-value of the test in a report."""
    if isinstance(node, dict):
        own = [node["p_value"]] if isinstance(node.get("p_value"), float) else []
        return own + [p for child in node.values() for p in _find_p(child)]
    return (
        [p for child in node for p in _find_p(child)] if isinstance(node, list) else []
    )


def _one(name, key="statistic"):
    return lambda: getattr(ss.tests, name)(PRE, POST)[key]


def _run(name):
    return lambda: ss.run_test(name, data=PRE, data2=POST)["statistic"]


def _many(name):
    return lambda: getattr(ss.tests, name)([PRE, MID, POST])["statistic"]


PAIRS = ["ttest_rel", "wilcoxon", "pearson", "spearman", "kendall"]
CALLS = {
    **{f"test_{n}": _one(f"test_{n}") for n in PAIRS},
    "test_theilsen": _one("test_theilsen", "slope"),
    **{f"run_test {n}": _run(n) for n in PAIRS},
    "run_test friedman": lambda: ss.run_test("friedman", groups=[PRE, MID, POST])[
        "statistic"
    ],
    **{
        f"test_{n}": _many(f"test_{n}")
        for n in ["friedman", "anova_rm", "icc", "kendalls_w"]
    },
    "test_cochran_q": lambda: ss.tests.test_cochran_q(_cut("yes"))["statistic"],
    "cohens_d": lambda: cohens_d(PRE, POST, paired=True),
    "bootstrap_ci": lambda: bootstrap_ci(PRE, _difference, data2=POST, paired=True)[
        "ci_lower"
    ],
    "report": lambda: _find_p(build_report({"pre": PRE, "post": POST}, "within"))[0],
    "recommend_test": lambda: ss.recommend_test({"a": PRE, "b": POST}, design="paired")[
        "checks"
    ]["normality"]["samples"][0]["p"],
    "run_all_applicable": lambda: ss.run_all_applicable(
        {"a": PRE, "b": POST}, design="paired"
    )["results"][0]["statistic"],
}
#: What the published 1.7.1 gives for the same calls.
OF_1_7_1 = {
    "test_ttest_rel": -4.528120578009408,
    "test_wilcoxon": 0.0,
    "test_pearson": 0.9349241257970992,
    "test_spearman": 0.942857142857143,
    "test_kendall": 0.8666666666666666,
    "test_theilsen": 1.142857142857143,
    "run_test ttest_rel": -4.528120578009408,
    "run_test wilcoxon": 0.0,
    "run_test pearson": 0.9349241257970992,
    "run_test spearman": 0.942857142857143,
    "run_test kendall": 0.8666666666666666,
    "run_test friedman": 7.0,
    "test_friedman": 14.61904761904762,
    "test_anova_rm": 30.06501240694823,
    "test_icc": 0.8884583448657635,
    "test_kendalls_w": 0.5833333333333334,
    "test_cochran_q": 1.8181818181818181,
    "cohens_d": -1.84859748498658,
    "bootstrap_ci": -1.6166666666666671,
    "report": 0.006236227784587574,
    "recommend_test": 0.714962635360289,
    "run_all_applicable": -4.528120578009408,
}


def _quietly(call):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return call()


@pytest.mark.parametrize("name", CALLS)
def test_filtered_long_table_gives_the_number_of_1_7_1(name):
    # Arrange
    call = CALLS[name]
    # Act
    number = _quietly(call)
    # Assert
    # The recommendation reports SciPy's Shapiro–Wilk p-value for the paired
    # differences. SciPy 1.17 and 1.18 differ in its last digits.
    tolerance = 1e-6 if name == "recommend_test" else 1e-12
    assert number == pytest.approx(OF_1_7_1[name], rel=tolerance, abs=0)


@pytest.mark.parametrize("name", CALLS)
def test_pairing_by_position_is_said_exactly_once(name):
    # Arrange
    call = CALLS[name]
    # Act
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        call()
    # Assert
    assert [
        str(w.message).count(".to_numpy()")
        for w in seen
        if "by position" in str(w.message)
    ] == [1]


def test_the_warning_names_the_safe_ways():
    # Arrange
    call = CALLS["test_ttest_rel"]
    # Act
    pairing = lambda: call()  # noqa: E731
    # Assert
    with pytest.warns(UserWarning, match=WAYS):
        pairing()


@pytest.mark.parametrize("labels", ["plain", "equal"])
def test_default_and_equal_labels_give_no_warning(labels):
    # Arrange
    plain = labels == "plain"
    a, b = (
        s.reset_index(drop=True) if plain else s.set_axis(list("uvwxyz"))
        for s in (PRE, POST)
    )
    # Act
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        ss.tests.test_ttest_rel(a, b)
    # Assert
    assert [w for w in seen if "by position" in str(w.message)] == []


def test_two_of_three_series_with_shared_labels_are_refused():
    # Arrange
    groups = [PRE, PRE.iloc[::-1], POST]
    # Act
    pairing = lambda: ss.tests.test_friedman(groups)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="different labels"):
        pairing()


def test_no_common_label_and_other_length_names_both_lengths():
    # Arrange
    shorter = POST.iloc[:-1]
    # Act
    pairing = lambda: ss.tests.test_ttest_rel(PRE, shorter)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=r"different lengths \(6 and 5\)"):
        pairing()


def test_repeated_labels_are_not_offered_a_pairing_by_label():
    # Arrange
    a, b = PRE.set_axis([1, 1, 2, 2, 3, 3]), POST.set_axis([1, 2, 3, 1, 2, 3])
    message = ""
    # Act
    try:
        ss.tests.test_ttest_rel(a, b)
    except ValueError as error:
        message = str(error)
    # Assert
    assert ("more than once" in message, "align" in message) == (True, False), message


def test_the_recommendation_notes_carry_the_pairing():
    # Arrange
    data = {"a": PRE, "b": POST}
    # Act
    notes = _quietly(lambda: ss.recommend_test(data, design="paired"))["notes"]
    # Assert
    assert [n["status"] for n in notes if "paired by position" in n["text"]] == ["note"]


def test_the_pairing_note_has_a_japanese_translation():
    # Arrange
    from pathlib import Path

    from babel.messages.mofile import read_mo

    here = Path(ss.__file__).parent / "_django/locale/ja/LC_MESSAGES/djangojs.mo"
    with here.open("rb") as file:
        known = {m.id for m in read_mo(file) if m.string}
    # Act
    notes = _quietly(lambda: ss.recommend_test([PRE, POST], design="paired"))["notes"]
    # Assert
    assert [n["msg"] in known for n in notes if "paired by position" in n["text"]] == [
        True
    ]


def test_the_report_text_carries_the_pairing():
    # Arrange
    data = {"pre": PRE, "post": POST}
    # Act
    report = _quietly(lambda: build_report(data, "within"))
    # Assert
    assert str(report["sections"]).count("paired by position") == 1
