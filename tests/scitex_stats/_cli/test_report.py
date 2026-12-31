#!/usr/bin/env python3
"""Tests for `scitex-stats report` (`_cli/report.py`) and the `generate_report` MCP handler.

Machine-readable assertions read ``result.stdout``, never ``result.output``:
click's ``output`` is stdout PLUS stderr, so a dependency warning on stderr
(figrecipe's font fallback, emitted once per process) leaked into the JSON parse
and made these cases pass or fail depending on which tests shared the worker.
stdout-only is also the contract being asserted — ``--json`` means stdout carries
the payload and nothing else.
"""

from __future__ import annotations

import asyncio
import json

import pytest
from click.testing import CliRunner

from scitex_stats._cli import main
from scitex_stats._mcp.handlers import generate_report_handler

CSV = "control,drug_a,drug_b\n5.1,6.3,5.9\n4.9,6.8,6.2\n5.6,6.1,6.0\n5.8,7.0,5.8\n6.0,6.6,6.4\n5.4,6.9,6.1\n5.2,6.4,\n5.7,7.2,\n"


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text(CSV, encoding="utf-8")
    return path


def test_report_dry_run_prints_summary_json(csv_path):
    # Arrange
    args = ["generate-report", str(csv_path), "--dry-run", "--json"]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert json.loads(result.stdout)["summary"]["posthoc"]["method"] == "games_howell"


def test_report_writes_requested_formats(csv_path, tmp_path):
    # Arrange
    out = tmp_path / "out" / "report.pdf"
    # Act
    result = CliRunner().invoke(main, ["generate-report", str(csv_path), "--out", str(out), "--format", "html,md", "--json"])
    # Assert
    assert sorted(json.loads(result.stdout)["paths"]) == ["figure", "html", "md"]


def test_report_long_format_uses_group_and_value_columns(tmp_path):
    # Arrange
    path = tmp_path / "long.csv"
    rows = ["group,score"] + [f"a,{v}" for v in (1.1, 1.3, 1.2, 1.4, 1.0)] + [f"b,{v}" for v in (2.1, 2.4, 2.2, 2.0, 2.3)]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    # Act
    result = CliRunner().invoke(main, ["generate-report", str(path), "--group-col", "group", "--value-col", "score", "--dry-run", "--json"])
    # Assert
    assert json.loads(result.stdout)["summary"]["groups"] == ["a", "b"]


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--dry-run", "--format", "pfd"], "Unknown report format"),
        (["--format", ","], "at least one report format"),
        (["--dry-run", "--group-col", "control"], "group_col and value_col"),
        (["--dry-run", "--subject-col", "control"], "group_col and value_col"),
        (
            ["--dry-run", "--group-col", "missing", "--value-col", "drug_a"],
            "missing",
        ),
    ],
)
def test_report_rejects_invalid_format_or_columns(csv_path, tmp_path, options, message):
    # Arrange
    args = [
        "generate-report",
        str(csv_path),
        "--out",
        str(tmp_path / "report"),
        *options,
    ]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (
        result.exit_code != 0 and "Error:" in result.stderr and message in result.stderr
    )


@pytest.mark.parametrize(
    ("design", "extra_row", "message"),
    [
        ("between", "", "within-subject"),
        ("within", "2,A,40\n", "Duplicate subject-condition"),
        ("within", ",A,40\n", "Missing subject ID"),
    ],
)
def test_report_refuses_invalid_subject_alignment(tmp_path, design, extra_row, message):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text(
        "subject,condition,score\n1,A,1\n2,A,3\n3,A,5\n1,B,4\n2,B,7\n3,B,6\n"
        + extra_row
    )
    args = [
        "generate-report",
        str(path),
        "--design",
        design,
        "--dry-run",
        "--subject-col",
        "subject",
        "--group-col",
        "condition",
        "--value-col",
        "score",
    ]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (
        result.exit_code != 0 and "Error:" in result.stderr and message in result.stderr
    )


def test_report_explains_output_path_error(csv_path, tmp_path):
    # Arrange
    parent = tmp_path / "file"
    parent.touch()
    args = [
        "generate-report",
        str(csv_path),
        "--format",
        "md",
        "--out",
        str(parent / "report"),
    ]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (
        result.exit_code == 1
        and "Error:" in result.stderr
        and str(parent) in result.stderr
    )


def test_report_reads_semicolon_delimited_csv(csv_path):
    # Arrange
    csv_path.write_text(CSV.replace(",", ";"))
    args = ["generate-report", str(csv_path), "--dry-run", "--json"]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert json.loads(result.stdout)["summary"]["groups"] == [
        "control",
        "drug_a",
        "drug_b",
    ]


@pytest.mark.parametrize("punctuation", [";", "|", "\t"])
def test_report_preserves_comma_csv_with_unquoted_punctuation(tmp_path, punctuation):
    # Arrange
    path = tmp_path / "paired.csv"
    path.write_text(
        f"subject{punctuation}id,condition,score\n"
        f"s{punctuation}1,A,1\ns{punctuation}2,A,3\ns{punctuation}3,A,5\n"
        f"s{punctuation}1,B,4\ns{punctuation}2,B,7\ns{punctuation}3,B,6\n"
    )
    args = [
        "generate-report",
        str(path),
        "--design",
        "within",
        "--dry-run",
        "--json",
        "--subject-col",
        f"subject{punctuation}id",
        "--group-col",
        "condition",
        "--value-col",
        "score",
    ]
    # Act
    result = CliRunner().invoke(main, args)
    summary = (
        json.loads(result.stdout)["summary"] if result.exit_code == 0 else result.stderr
    )
    # Assert
    assert isinstance(summary, dict) and (summary["groups"], summary["n"]) == (
        ["A", "B"],
        [3, 3],
    ), summary


@pytest.mark.parametrize(
    ("separator", "id_punctuation", "line_break"),
    [(",", ";", ""), (",", "|", "\n"), (";", "", "\n")],
)
def test_report_reads_csv_when_sniff_cuts_through_a_quoted_record(
    tmp_path, separator, id_punctuation, line_break
):
    # Arrange
    path = tmp_path / "paired.csv"
    subject_col = f"subject{id_punctuation}id"
    note = f"{'x' * 35_000}{line_break}{'y' * 35_000}"
    records = [
        (subject_col, "condition", "score", "notes"),
        (f"s{id_punctuation}1", "A", "1", f'"{note}"'),
        (f"s{id_punctuation}2", "A", "3", "short"),
        (f"s{id_punctuation}3", "A", "5", "short"),
        (f"s{id_punctuation}1", "B", "4", "short"),
        (f"s{id_punctuation}2", "B", "7", "short"),
        (f"s{id_punctuation}3", "B", "6", "short"),
    ]
    path.write_text("\n".join(separator.join(row) for row in records) + "\n")
    args = [
        "generate-report",
        str(path),
        "--design",
        "within",
        "--dry-run",
        "--json",
        "--subject-col",
        subject_col,
        "--group-col",
        "condition",
        "--value-col",
        "score",
    ]
    # Act
    result = CliRunner().invoke(main, args)
    summary = (
        json.loads(result.stdout)["summary"] if result.exit_code == 0 else result.stderr
    )
    # Assert
    assert isinstance(summary, dict) and (summary["groups"], summary["n"]) == (
        ["A", "B"],
        [3, 3],
    ), summary


def test_mcp_generate_report_returns_paths(tmp_path):
    # Arrange
    data = {"A": [5.1, 4.9, 5.6, 5.8], "B": [6.3, 6.8, 6.1, 7.0]}
    # Act
    out = asyncio.run(generate_report_handler(data=data, output=str(tmp_path / "r.pdf"), formats=["md"]))
    # Assert
    assert out["success"] is True and out["paths"]["md"].endswith("r.md")


def test_mcp_generate_report_requires_one_data_source():
    # Arrange
    kwargs = {}
    # Act
    out = asyncio.run(generate_report_handler(**kwargs))
    # Assert
    assert out["success"] is False


def test_json_output_is_pure_when_no_pdf_renderer_is_installed(csv_path):
    """The renderer's import banner must never reach stdout: it corrupted --json."""
    # Arrange
    args = ["generate-report", str(csv_path), "--dry-run", "--json"]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (result.stdout.startswith("{"), json.loads(result.stdout)["summary"]["design"]) == (True, "between")


def test_the_bare_report_alias_still_runs(csv_path, tmp_path):
    # Arrange: `report` is the pre-rename name, a hidden alias that warns on stderr.
    args = ["report", str(csv_path), "--dry-run", "--json"]
    # Act
    result = CliRunner().invoke(main, args, env={"XDG_RUNTIME_DIR": str(tmp_path)})
    payload = json.loads(result.stdout)
    # Assert
    assert (result.exit_code, "generate-report" in result.stderr, payload["summary"]["primary_test"]) == (0, True, "welch_anova")


def test_generate_report_refuses_to_overwrite_without_yes(csv_path, tmp_path):
    # Arrange: a report already sits at the target path.
    out = tmp_path / "existing.pdf"
    out.write_bytes(b"earlier report")
    args = ["generate-report", str(csv_path), "--out", str(out), "--format", "md"]
    # Act
    refused = CliRunner().invoke(main, args)
    allowed = CliRunner().invoke(main, args + ["--yes"])
    # Assert
    assert (refused.exit_code, out.read_bytes() == b"earlier report", allowed.exit_code) == (1, True, 0)


def test_generate_report_refuses_to_overwrite_an_existing_sidecar(csv_path, tmp_path):
    """The guard used to check only --out, so an existing same-stem .html was
    silently replaced."""
    # Arrange: nothing at the named PDF path, but an HTML sidecar already there.
    out = tmp_path / "report.pdf"
    sidecar = tmp_path / "report.html"
    sidecar.write_text("earlier report", encoding="utf-8")
    args = ["generate-report", str(csv_path), "--out", str(out), "--format", "html"]
    # Act
    refused = CliRunner().invoke(main, args)
    allowed = CliRunner().invoke(main, args + ["--yes"])
    # Assert
    assert (refused.exit_code, "already exist" in refused.output, allowed.exit_code, sidecar.read_text(encoding="utf-8") != "earlier report") == (1, True, 0, True)


# EOF
