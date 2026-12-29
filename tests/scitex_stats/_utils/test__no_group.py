"""Rows without a group: one rule through every way of reading a long table.

A blank group cell was a group of its own through the report and through
``test_anova`` and its siblings: two real groups became three.
"""

import asyncio

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

import scitex_stats as ss
from scitex_stats._cli.report import report as command
from scitex_stats._mcp._handlers._report import generate_report_handler
from scitex_stats._mcp._handlers._run_test import run_test_handler
from scitex_stats._utils._csv_support import resolve_groups
from scitex_stats.reporting._pdf import build_report

SENTENCE = "2 rows without a group were left out (N = 10 of 12)"
ROWS = [("A", v) for v in (5, 6, 7, 8, 9)] + [("B", v) for v in (1, 2, 3, 4, 6)]
SPEC = {"type": "between", "group_col": "group", "value_col": "v"}
EXPECTED = (3.41, 7.71, 0.010, 10)


def _file(tmp_path, blank="", rows=ROWS):
    source = tmp_path / "long.csv"
    source.write_text("group,v\n" + "".join(f"{g},{v}\n" for g, v in rows) + f"{blank},20\n{blank},22\n")
    return str(source)


def _from_report(model):
    summary = model["summary"]
    apa = summary["primary_apa"]
    return (
        float(apa.split("= ")[1].split(",")[0]),
        float(apa.split("t(")[1].split(")")[0]),
        float("0" + apa.split("p = ")[1].split(",")[0]),
        sum(summary["n"]),
    )


def _from_result(result, p="pvalue"):
    return (
        round(abs(result["statistic"]), 2),
        round(result["df"], 2),
        round(result[p], 3),
        12 - result.get("rows_without_group", 2),
    )


def _python_report(path, tmp_path):
    return _from_report(build_report(path, SPEC))


def _python_frame(path, tmp_path):
    return _from_report(build_report(pd.read_csv(path), SPEC))


def _command_line(path, tmp_path):
    ran = CliRunner().invoke(command, [path, "--group-col", "group", "--value-col", "v", "--dry-run", "--json"])
    assert SENTENCE in ran.output, ran.output
    import json

    text = ran.output[ran.output.index("{") : ran.output.rindex("}") + 1]
    return _from_report(json.loads(text))


def _tool_report(path, tmp_path):
    out = asyncio.run(generate_report_handler(
        data_file=path, output=str(tmp_path / "r.md"), formats=["md"], group_col="group", value_col="v"))
    return _from_report(out)


def _tool_test(path, tmp_path):
    out = asyncio.run(run_test_handler("ttest_welch", data_file=path, group_col="group", value_col="v"))
    if not out["success"]:
        raise ValueError(out["error"])
    return _from_result(out, "p_value")


def _python_groups(path, tmp_path):
    groups, _ = resolve_groups(path, "v", "group")
    return _from_result(ss.run_test("ttest_welch", data=groups[0], data2=groups[1]))


DOORS = [_python_report, _python_frame, _command_line, _tool_report, _tool_test, _python_groups]


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("blank", ["", "   "], ids=["empty", "spaces"])
def test_every_door_gives_the_same_answer(tmp_path, blank):
    # Arrange
    path = _file(tmp_path, blank)
    # Act
    answers = {door.__name__: door(path, tmp_path) for door in DOORS}
    # Assert
    assert answers == {door.__name__: EXPECTED for door in DOORS}


@pytest.mark.parametrize("blank", ["", "   "], ids=["empty", "spaces"])
def test_python_warns_and_gives_the_count_left(tmp_path, blank):
    # Arrange
    path = _file(tmp_path, blank)
    # Act
    reading = lambda: resolve_groups(path, "v", "group")  # noqa: E731
    # Assert
    with pytest.warns(UserWarning, match=r"N = 10 of 12"):
        reading()


@pytest.mark.filterwarnings("ignore")
def test_the_report_has_the_field_and_the_sentence(tmp_path):
    # Arrange
    path = _file(tmp_path)
    # Act
    model = build_report(path, SPEC)
    # Assert
    assert (model["summary"].get("rows_without_group"), SENTENCE in str(model["sections"])) == (2, True)


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("name", ["test_anova", "test_welch_anova", "test_kruskal"])
def test_group_tests_leave_the_rows_out_and_say_so(tmp_path, name):
    # Arrange
    test = getattr(ss.tests, name)
    clean = test(data=pd.DataFrame(ROWS, columns=["group", "v"]), value_col="v", group_col="group")
    # Act
    out = test(data=_file(tmp_path, "  "), value_col="v", group_col="group")
    # Assert
    assert (out["statistic"], out.get("rows_without_group")) == (clean["statistic"], 2)


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("door", [_python_report, _python_groups, _tool_test], ids=lambda f: f.__name__)
def test_one_group_left_is_a_clear_error(tmp_path, door):
    # Arrange
    path = _file(tmp_path, rows=[row for row in ROWS if row[0] == "A"])
    # Act
    try:
        answer = str(door(path, tmp_path))
    except ValueError as error:
        answer = str(error)
    # Assert
    assert "Fewer than two groups remain" in answer


def _repeated():
    rng = np.random.default_rng(1)
    rows = [(s, c, float(rng.normal(i, 1))) for s in range(8) for i, c in enumerate(["x", "y", "z"])]
    return pd.DataFrame(rows, columns=["id", "cond", "v"])


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("name", ["test_friedman", "test_anova_rm"])
def test_repeated_measures_leave_out_rows_without_a_condition(name):
    # Arrange
    test = getattr(ss.tests, name)
    columns = dict(subject_col="id", condition_col="cond", value_col="v")
    clean = _repeated()
    dirty = pd.concat([clean, pd.DataFrame([(0, "  ", 9.0), (1, None, 9.0)], columns=clean.columns)])
    # Act
    out = test(dirty, **columns)
    # Assert
    assert (out["statistic"], out.get("rows_without_group")) == (test(clean, **columns)["statistic"], 2)


@pytest.mark.filterwarnings("ignore")
def test_two_way_anova_leaves_out_rows_with_a_blank_level():
    # Arrange
    y = [1.0, 2.0, 4.0, 8.0, 3.0, 5.0, 9.0, 7.0]
    a, b = ["p", "p", "q", "q"] * 2, ["m", "n"] * 4
    clean = ss.tests.test_anova_2way(y, a, b)
    # Act
    out = ss.tests.test_anova_2way(y + [50.0], a + ["  "], b + ["m"])
    # Assert
    assert [r["statistic"] for r in out] == [r["statistic"] for r in clean]
