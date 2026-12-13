#!/usr/bin/env python3
# File: tests/scitex_stats/_django/_page_js.py
"""The calculator page's scripts, in template order, as one source text.

Source-level tests search the page's JavaScript; reading the scripts the
template loads (rather than one file) keeps them valid when a script is split.
"""

from __future__ import annotations

import re
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[3] / "src/scitex_stats/_django"


def page_js() -> str:
    html = (APP_ROOT / "templates/stats/stats.html").read_text(encoding="utf-8")
    names = re.findall(r"app_static 'stats/js/([\w.-]+\.js)'", html)
    return "\n".join(
        (APP_ROOT / "static/stats/js" / name).read_text(encoding="utf-8")
        for name in names
    )


# EOF
