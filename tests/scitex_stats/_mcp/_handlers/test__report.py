"""MCP ``generate_report``: a file with one row per value (a group and a number).

The command line and the Python API read such a file with ``group_col`` and
``value_col``; the tool had no such arguments and answered "Group 'group' has
0 usable value(s)".
"""

import asyncio

import pytest

from scitex_stats._mcp._handlers._report import generate_report_handler
from scitex_stats._mcp.tool_schemas import get_tool_schemas
from scitex_stats.reporting._pdf import build_report

ARGUMENTS = ["group_col", "value_col", "subject_col", "y_label"]
ROWS = [
    ("web", 120), ("app", 101), ("web", 131), ("app", 99), ("web", 125),
    ("app", 104), ("web", 140), ("app", 97), ("web", 118), ("app", 108),
]


def _file(tmp_path):
    source = tmp_path / "long.csv"
    source.write_text("group,response_ms\n" + "".join(f"{g},{v}\n" for g, v in ROWS))
    return source


def _call(tmp_path, **kwargs):
    kwargs.setdefault("data_file", str(_file(tmp_path)))
    kwargs.setdefault("output", str(tmp_path / "report.md"))
    return asyncio.run(generate_report_handler(formats=["md"], **kwargs))


def test_group_col_and_value_col_give_the_result_of_the_python_api(tmp_path):
    # Arrange
    spec = {"type": "between", "group_col": "group", "value_col": "response_ms"}
    expected = build_report(str(_file(tmp_path)), spec)["summary"]["primary_apa"]
    # Act
    out = _call(tmp_path, group_col="group", value_col="response_ms")
    # Assert
    assert out["summary"]["primary_apa"] == expected, out


def test_subject_col_pairs_the_values_by_subject(tmp_path):
    # Arrange
    source = tmp_path / "within.csv"
    before, after = [10, 12, 13, 15, 18, 21], [14, 15, 19, 18, 24, 29]
    rows = [f"{s},before,{v}\n" for s, v in enumerate(before)]
    rows += [f"{s},after,{v}\n" for s, v in reversed(list(enumerate(after)))]
    source.write_text("id,time,score\n" + "".join(rows))
    wide = build_report({"before": before, "after": after}, "within")
    # Act
    out = _call(
        tmp_path, data_file=str(source), design="within",
        group_col="time", value_col="score", subject_col="id",
    )
    # Assert
    assert out["summary"]["primary_apa"] == wide["summary"]["primary_apa"], out


def test_y_label_names_the_values_in_the_report(tmp_path):
    # Arrange
    kwargs = dict(group_col="group", value_col="response_ms", y_label="Latency")
    # Act
    _call(tmp_path, **kwargs)
    # Assert
    assert "Latency by group" in (tmp_path / "report.md").read_text()


def test_a_file_without_the_arguments_says_what_to_pass(tmp_path):
    # Arrange
    expected = "pass group_col='group' and value_col='response_ms'"
    # Act
    out = _call(tmp_path)
    # Assert
    assert expected in out["error"]


def test_a_column_that_does_not_exist_is_named_with_those_that_do(tmp_path):
    # Arrange
    expected = "Columns not found: ['arm']. Available: ['group', 'response_ms']"
    # Act
    out = _call(tmp_path, group_col="arm", value_col="response_ms")
    # Assert
    assert expected in out["error"]


def test_the_column_arguments_are_refused_with_inline_data(tmp_path):
    # Arrange
    data = {"a": [1, 2, 3], "b": [4, 5, 7]}
    # Act
    out = asyncio.run(
        generate_report_handler(data=data, output=str(tmp_path / "r.md"), group_col="g")
    )
    # Assert
    assert "data_file" in out.get("error", ""), out


@pytest.mark.parametrize("argument", ARGUMENTS)
def test_both_descriptions_of_the_tool_have_the_argument(argument):
    # Arrange
    from scitex_stats import _server

    listed = next(t for t in get_tool_schemas() if t.name == "generate_report")
    # Act
    served = asyncio.run(_server.mcp.get_tool("generate_report")).parameters
    # Assert
    assert argument in served["properties"] and argument in listed.inputSchema["properties"]


def _with_unnamed_rows(tmp_path, cell):
    # Its own name: _call writes long.csv again before every call.
    source = tmp_path / "unnamed.csv"
    source.write_text(_file(tmp_path).read_text() + f"{cell},500\n{cell},501\n")
    return str(source)


@pytest.mark.parametrize("cell", ["", "   "])
def test_a_row_without_a_group_belongs_to_no_group(tmp_path, cell):
    # Arrange
    expected = _call(tmp_path, group_col="group", value_col="response_ms")["summary"]["primary_apa"]
    source = _with_unnamed_rows(tmp_path, cell)
    # Act
    out = _call(tmp_path, data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert (out["summary"]["primary_apa"], out["summary"].get("rows_without_group")) == (expected, 2), out


def test_the_report_text_says_how_many_rows_were_left_out(tmp_path):
    # Arrange
    source = _with_unnamed_rows(tmp_path, "")
    # Act
    _call(tmp_path, data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert "2 rows without a group were left out" in (tmp_path / "report.md").read_text()
