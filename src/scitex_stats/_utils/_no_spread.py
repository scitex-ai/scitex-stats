#!/usr/bin/env python3
"""One shared answer to the question "do these values have any spread?".

Floating point leaves a spread of about 1e-16 of the size of the values in
data that are constant on paper: [1.1, 2.1] - [1, 2] has a standard deviation
of 2e-16, not 0. A test for ``sd == 0`` lets that noise pass, and a t of 9e14
with p = 2.5e-59 comes out instead of "undefined".
"""

from __future__ import annotations

import numpy as np

#: A spread at or below this share of the size of the values is rounding noise.
RELATIVE_TOLERANCE = 1e-12


def has_no_spread(spread, *values) -> bool:
    """Tell whether ``spread`` is only the rounding noise of ``values``.

    Parameters
    ----------
    spread : float
        A standard deviation or a standard error.
    *values : array-like
        The values the spread was computed from. For a difference pass the
        two ORIGINAL columns, not the difference: the noise of (x + 0.1) - x
        has the size of x, not of 0.1.

    Returns
    -------
    bool
        True for a spread of exactly zero and for a spread at or below
        RELATIVE_TOLERANCE times the largest absolute value. False for a
        spread that is not finite: missing is not the same as none.
    """
    spread = float(spread)
    if not np.isfinite(spread):
        return False
    if spread == 0:
        return True
    sizes = [np.abs(np.asarray(v, dtype=float)).ravel() for v in values]
    merged = np.concatenate(sizes) if sizes else np.empty(0)
    merged = merged[np.isfinite(merged)]
    scale = float(merged.max()) if merged.size else 0.0
    return spread <= RELATIVE_TOLERANCE * scale
