#!/usr/bin/env python3
"""Guard: a p-value is shown to readers only through the shared formatter.

``format_p`` / ``format_p_text`` / ``format_p_exact`` in
``scitex_stats._utils._apa._numbers`` are the single source of truth for p
display. Formatting a p-value inline with fixed decimals (``f"{p:.4f}"``)
turns a tiny p such as 1.88e-122 into ``0.0000``; this test fails on any new
f-string in the package that does so.
"""

import ast
import re
from pathlib import Path

import pytest

import scitex_stats

SRC = Path(scitex_stats.__file__).parent
FORMATTER = SRC / "_utils" / "_apa" / "_numbers.py"

# Names that hold a p-value: p, pval*, p_val*, pvalue*, p_value*, *_p,
# *_pval*, *_pvalue*, p_adj*, p_corr*, p_raw*.
P_NAME = re.compile(
    r"^(p|pval\w*|p_val\w*|pvalue\w*|p_value\w*|\w+_p|\w*_pval\w*|\w*_pvalue\w*"
    r"|p_adj\w*|p_corr\w*|p_raw\w*)$",
    re.IGNORECASE,
)
# In the format-spec mini-language a "." only ever introduces a precision,
# including a nested one such as f"{p:.{dp}f}".
PRECISION = re.compile(r"\.")


def _inline_p_formats(path: Path, root: Path = SRC) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.FormattedValue) and node.format_spec is not None):
            continue
        spec = "".join(
            v.value for v in node.format_spec.values if isinstance(v, ast.Constant)
        )
        if not PRECISION.search(spec):
            continue
        expr = ast.unparse(node.value)
        tokens = [t for t in re.split(r"[\[\]\.'\"() ,]+", expr) if t]
        if any(P_NAME.match(t) for t in tokens):
            found.append(f"{path.relative_to(root)}:{node.lineno}: {{{expr}:{spec}}}")
    return found


@pytest.mark.parametrize(
    "line, flagged",
    [
        ('f"p = {pvalue:.4f}"', True),
        ("f\"$p$ = {result['pvalue']:.4f}\"", True),
        ("f\"p_adj = {r['pvalue_adjusted']:.3e}\"", True),
        ('f"p = {p_value:.{dp}f}"', True),
        ('f"t = {t_stat:.3f}"', False),
        ('f"{format_p_text(pvalue)}"', False),
    ],
)
def test_guard_flags_only_inline_p_precision(tmp_path, line, flagged):
    # Arrange
    sample = tmp_path / "sample.py"
    sample.write_text(f"msg = {line}\n", encoding="utf-8")
    # Act
    hits = _inline_p_formats(sample, root=tmp_path)
    # Assert
    assert bool(hits) is flagged


def test_no_inline_fixed_decimal_p_formatting_in_package():
    # Arrange
    files = [f for f in sorted(SRC.rglob("*.py")) if f != FORMATTER]
    # Act
    offenders = [hit for f in files for hit in _inline_p_formats(f)]
    # Assert
    assert offenders == [], (
        "Format p-values with scitex_stats.format_p / format_p_text / "
        "format_p_exact, not inline fixed decimals:\n" + "\n".join(offenders)
    )


# EOF
