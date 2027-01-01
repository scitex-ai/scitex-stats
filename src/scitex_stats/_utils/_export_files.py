#!/usr/bin/env python3
# File: scitex_stats/_utils/_export_files.py
# ----------------------------------------
from __future__ import annotations

"""File-export wrappers and the in-process `convert_results` switch.

Split out from `_normalizers.py` so the file-size budget stays
honoured. Re-exported through `_normalizers.export_results`,
`export_summary`, `convert_results` for backward compatibility.
"""

import json as _json
import os
import warnings
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

import pandas as pd

from ._csv_support import _find_legacy_footer
from ._normalize_core import force_dataframe, to_dict


def _write_table(df: pd.DataFrame, path: str | Path, **kwargs) -> None:
    local = Path(path)
    if kwargs.get("mode", "w").startswith("a") and local.is_file():
        with local.open("r+b") as stream:
            footer = _find_legacy_footer(stream)
            if footer is not None:
                offset, signature = footer
                stream.seek(offset)
                try:
                    df.to_csv(stream, index=False, **kwargs)
                    stream.truncate()
                except BaseException:
                    stream.seek(offset)
                    stream.write(signature)
                    stream.truncate()
                    raise
                return
    df.to_csv(path, index=False, **kwargs)


def export_results(
    results: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    path: str,
    format: Optional[str] = None,
    **kwargs,
) -> str:
    """Export test results, inferring the format from the extension by default.

    CSV, TSV and TXT signatures are written to ``<path>.signature.txt``.
    If permission to write the signature is denied, warn and return the saved table path.
    """
    if format is None:
        _, ext = os.path.splitext(path)
        format = ext.lstrip(".").lower()

    if not isinstance(results, pd.DataFrame):
        df = force_dataframe(results)
    else:
        df = results

    from ._export_reports import _get_scitex_signature

    if format in ("csv", "txt", "tsv"):
        if format == "csv":
            _write_table(df, path, **kwargs)
        else:
            _write_table(df, path, sep="\t", **kwargs)
        signature_path = Path(f"{path}.signature.txt")
        signature = f"{_get_scitex_signature('excel')}\n"
        try:
            signature_path.write_text(signature, encoding="utf-8")
        except PermissionError:
            warnings.warn(
                f"Table saved to {path}, but permission denied writing signature "
                f"to {signature_path}",
                stacklevel=2,
            )
    elif format == "json":
        data = {
            "data": df.to_dict("records"),
            "metadata": {
                "generated_by": "SciTeX Stats",
                "timestamp": _get_scitex_signature("excel").split(" | ")[1],
                "description": (
                    "Professional Statistical Analysis Framework "
                    "for Scientific Computing"
                ),
            },
        }
        with open(path, "w") as f:
            _json.dump(data, f, indent=2, **kwargs)
    elif format == "xlsx":
        df.to_excel(path, index=False, **kwargs)
    elif format in ("latex", "tex"):
        latex_str = df.to_latex(index=False, **kwargs)
        latex_str += f"\n% {_get_scitex_signature('excel')}\n"
        with open(path, "w") as f:
            f.write(latex_str)
    else:
        raise ValueError(
            f"Unsupported format: {format}. "
            "Use 'csv', 'txt', 'json', 'xlsx', or 'latex'"
        )
    return path


def export_summary(
    results: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    path: str,
    columns: Optional[List[str]] = None,
    format: Optional[str] = None,
    **kwargs,
) -> str:
    """Export a column-filtered summary of test results."""
    default_columns = columns is None
    if columns is None:
        columns = [
            "test_method",
            "var_x",
            "var_y",
            "n_x",
            "n_y",
            "statistic",
            "pvalue",
            "pvalue_adjusted",
            "correction_method",
            "pstars",
            "rejected",
            "effect_size",
            "effect_size_metric",
            "effect_size_interpretation",
        ]

    if not isinstance(results, pd.DataFrame):
        df = force_dataframe(results)
    else:
        df = results

    available_cols = [c for c in columns if c in df.columns]
    if default_columns:  # no empty columns for results without a correction
        corrected = ("pvalue_adjusted", "correction_method")
        available_cols = [
            c for c in available_cols if c not in corrected or df[c].notna().any()
        ]
    df_summary = df[available_cols]
    return export_results(df_summary, path, format=format, **kwargs)


def convert_results(
    results: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    return_as: Literal[
        "dict", "dataframe", "markdown", "json", "latex", "html", "text"
    ] = "dict",
    **kwargs,
) -> Union[dict, List[dict], pd.DataFrame, str]:
    """Convert results between in-memory formats; `export_results` writes a file."""
    if return_as == "dict":
        if isinstance(results, dict):
            return results
        if isinstance(results, list):
            return results
        if isinstance(results, pd.DataFrame):
            return (
                results.to_dict("records")
                if len(results) > 1
                else to_dict(results, row=0)
            )

    if return_as == "dataframe":
        return force_dataframe(results)

    if return_as == "markdown":
        return force_dataframe(results).to_markdown(index=False, **kwargs)

    if return_as == "json":
        return force_dataframe(results).to_json(orient="records", indent=2, **kwargs)

    if return_as == "latex":
        return force_dataframe(results).to_latex(index=False, **kwargs)

    if return_as == "html":
        return force_dataframe(results).to_html(index=False, **kwargs)

    if return_as == "text":
        return force_dataframe(results).to_string(index=False, **kwargs)

    if return_as == "csv":
        return force_dataframe(results).to_csv(index=False, **kwargs)

    raise ValueError(
        f"Unknown return_as format: {return_as}. "
        "Use 'dict', 'dataframe', 'markdown', 'json', 'latex', 'html', or 'text'"
    )


# EOF
