#!/usr/bin/env python3
# File: src/scitex_stats/_utils/_power.py

"""Power of the t-tests: the names of :mod:`scitex_stats.power._power`, for internal use."""

from scitex_stats.power._power import (  # noqa: F401
    main,
    parse_args,
    power_ttest,
    run_main,
    sample_size_ttest,
)

__all__ = ["power_ttest", "sample_size_ttest"]

# EOF
