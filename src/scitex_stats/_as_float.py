#!/usr/bin/env python3
# File: scitex_stats/_as_float.py
"""The values of a sample as float64, before anything is calculated from them."""

from __future__ import annotations

from typing import Any

import numpy as np

__all__ = ["as_float"]


def as_float(values: Any, name: str = "data") -> np.ndarray:
    """``values`` as a float64 array; anything but numbers is refused.

    NumPy calculates in the type of its input. In uint8 10 - 12 is 254, and SciPy hands
    the type on, so a test of small integers has to start with this conversion. None
    becomes NaN; text raises ``InputIntegrityError`` and is never read as a number.
    """
    from ._provenance import _to_float_array

    return _to_float_array(name, values)[0]


# EOF
