"""Validate contingency-table counts before computing a test."""

import numpy as np

from scitex_stats._provenance import as_float


def as_counts(observed: np.ndarray) -> np.ndarray:
    """Accept exact counts, including floating-point representations of integers."""
    counts = as_float(observed, "observed")
    if not np.all(np.isfinite(counts) & (counts >= 0) & (counts == np.floor(counts))):
        raise ValueError(
            "Contingency table counts must be finite non-negative integers."
        )
    return observed if observed.dtype.kind in "iu" else counts
