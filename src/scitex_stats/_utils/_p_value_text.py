"""Make numerical zero visible at the point where a p-value is reported."""

import math
from typing import Optional


def p_value_text(p) -> Optional[str]:
    """Leave ordinary values alone, including missing or undefined tests."""
    if p is None:
        return None
    value = float(p)
    if value == 0:
        return "< 1e-300"
    if math.isfinite(value) and 0 < value < 1e-300:
        return repr(value)
    return None
