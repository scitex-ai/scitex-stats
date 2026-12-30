#!/usr/bin/env python3
# File: src/scitex_stats/_cli/direct.py

"""CLI workers for the eight tests with a JSON body (the six ``_direct`` operations).

Each worker takes the same JSON body the REST operation takes — as a
``--body`` string, a ``--body-file`` path, or ``-`` for stdin — and calls the
same ``scitex_stats._rest._direct`` handler through a minimal call shim, so
validation, caps and output are identical on both surfaces.
"""

from __future__ import annotations

import json
import sys
from types import SimpleNamespace
from typing import Any, Callable, Dict

import click

_HANDLERS: Dict[str, str] = {
    "execute-factorial-anovas": "run_factorial_anovas",
    "execute-repeated-measures": "run_repeated_measures",
    "execute-paired-tables": "run_paired_tables",
    "execute-agreements": "run_agreements",
    "execute-robust-regressions": "run_robust_regressions",
    "execute-normality-checks": "run_normality_checks",
}


def _read_body(body: str | None, body_file: str | None) -> Dict[str, Any]:
    given = [v for v in (body, body_file) if v is not None]
    if len(given) != 1:
        raise SystemExit("Error: pass exactly one of --body or --body-file.")
    text = body if body is not None else None
    if body_file is not None:
        if body_file == "-":
            text = sys.stdin.read()
        else:
            try:
                with open(body_file, encoding="utf-8") as f:
                    text = f.read()
            except (OSError, UnicodeError) as exc:
                raise click.ClickException(f"Cannot read {body_file}: {exc}") from exc
    assert text is not None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Error: body is not valid JSON: {exc}") from None
    if not isinstance(payload, dict):
        raise SystemExit("Error: body must be a JSON object.")
    return payload


def run_direct(
    *,
    operation: str,
    body: str | None = None,
    body_file: str | None = None,
    as_json: bool = True,
) -> int:
    """Run one direct-call operation on a JSON body. Returns 0 on success."""
    try:
        from scitex_stats._rest import _direct as direct
    except ImportError as exc:
        raise click.ClickException(str(exc)) from exc

    handler: Callable = getattr(direct, _HANDLERS[operation])
    params = _read_body(body, body_file)
    call = SimpleNamespace(params=params, limits=None)
    try:
        out = handler(call)
    except direct.ApiProblem as exc:
        raise click.ClickException(exc.detail) from exc
    from .stats import _emit as emit

    emit(out, as_json=as_json)
    return 0


# EOF
