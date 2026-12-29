#!/usr/bin/env python3
# File: src/scitex_stats/_mcp/_handlers/_report.py

"""MCP handler: bundled statistical report (PDF + HTML + Markdown)."""

from __future__ import annotations

import asyncio

__all__ = ["generate_report_handler"]


async def generate_report_handler(
    data: list | dict | None = None,
    data_file: str | None = None,
    output: str = "report.pdf",
    design: str = "between",
    group_names: list | None = None,
    alpha: float = 0.05,
    posthoc: str = "auto",
    formats: list | None = None,
    title: str = "Statistical report",
    group_col: str | None = None,
    value_col: str | None = None,
    subject_col: str | None = None,
    y_label: str = "Value",
) -> dict:
    """Run :func:`scitex_stats.report` off the event loop; never raises."""
    try:
        if (data is None) == (data_file is None):
            raise ValueError("Provide exactly one of 'data' or 'data_file'")
        from pathlib import Path

        # The spec the command line builds from --group-col and its companions.
        named = {"group_col": group_col, "value_col": value_col, "subject_col": subject_col}
        named = {key: value for key, value in named.items() if value}
        if named and data_file is None:
            raise ValueError(f"{', '.join(named)} name columns of a file; pass data_file")
        # A row with an empty group cell belongs to no group, as in run_test.
        spec = {"type": design, **named, "leave_out_unnamed": True} if named else design

        from scitex_stats.reporting._pdf import FORMATS, planned_paths, report

        wanted = FORMATS if formats is None else formats
        targets = planned_paths(output, wanted) if output is not None else ()
        previous = {path for path in targets if path.is_file()}

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: report(
                data if data is not None else data_file, spec, output, formats=formats,
                group_names=group_names, alpha=alpha, posthoc=posthoc, title=title, y_label=y_label,
            ),
        )
        response = {
            "success": True,
            "paths": result["paths"],
            "sections": result["sections"],
            "summary": result["summary"],
        }
        replaced = [str(p) for p in result["paths"].values() if Path(p) in previous]
        if replaced:
            response.update(replaced=True, replaced_paths=replaced)
        return response
    except Exception as e:
        return {"success": False, "error": f"{type(e).__name__}: {e}"}


# EOF
