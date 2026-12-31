#!/usr/bin/env python3
# File: src/scitex_stats/_cli/verify.py

"""``scitex-stats verify`` — check a saved result against its provenance receipt."""

from __future__ import annotations

import json
import sys

import click


@click.command("verify")
@click.argument("result_file", type=click.Path(exists=True, dir_okay=False))
@click.argument("data", required=False)
@click.option("--x", default=None, help="CSV/TSV column for the first sample.")
@click.option(
    "--y", default=None, help="CSV/TSV column for the second sample (requires --x)."
)
@click.option(
    "--groups", default=None, help="CSV/TSV columns for K groups (instead of --x/--y)."
)
@click.option(
    "--no-recompute",
    is_flag=True,
    default=False,
    help="Only check hashes. Full verification requires recomputation.",
)
@click.option(
    "--json/--no-json", "as_json", default=True, help="JSON report (default)."
)
def verify(result_file, data, x, y, groups, no_recompute, as_json):
    """Verify RESULT_FILE (a saved result JSON) bit-for-bit.

    Checks the receipt hash, the result hash, the input-data hashes and a
    recompute. Without DATA the copy embedded in the receipt is used.
    DATA accepts CSV, TSV, NPY, JSON, or - to read a JSON array from stdin.
    Exit code 0 for full verification, 1 for an incomplete or failed check,
    and 2 for usage errors.

    \b
    Example:
        $ scitex-stats verify result.json
        $ scitex-stats verify result.json data.csv --x group_a --y group_b
        $ scitex-stats verify result.json data.csv --groups a,b,c --no-recompute
    """
    from scitex_stats._verify import verify as _verify

    from .stats import _test_input_kwargs

    kwargs = {}
    if data is None:
        if any(option is not None for option in (x, y, groups)):
            raise click.UsageError("Column options require DATA.")
    else:
        kwargs = _test_input_kwargs(data, x, y, groups)

    try:
        report = _verify(result_file, recompute=not no_recompute, **kwargs)
    except (OSError, ValueError) as exc:
        raise click.ClickException(f"{result_file}: {exc}") from exc
    except (AttributeError, KeyError, TypeError) as exc:
        raise click.ClickException(
            f"{result_file}: Invalid provenance receipt."
        ) from exc
    if as_json:
        click.echo(json.dumps(report, indent=2, default=str))
    else:
        click.echo(report["summary"])
        for check in report["checks"]:
            click.echo(f"  {check['status']:4s}  {check['name']:9s}  {check['detail']}")
        for warning in report.get("warnings", ()):
            click.echo(f"  warn  {warning}")
    sys.exit(0 if report["verified"] else 1)


# EOF
