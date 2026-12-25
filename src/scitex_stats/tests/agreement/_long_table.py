#!/usr/bin/env python3
# File: scitex_stats/tests/agreement/_long_table.py
"""A long table of scores (one row for each score) as subjects x raters."""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = ["scores_by_rater"]


def scores_by_rater(
    data: pd.DataFrame, subj_col: str, rater_col: str, score_col: str
) -> np.ndarray:
    """The (n_subjects, k_raters) matrix; NaN where a rater gave no score.

    A second score of one rater for one subject raises ``ValueError``: the mean of
    the two is no rating anybody gave, and it raises the agreement.
    """
    rows = data[[subj_col, rater_col, score_col]].dropna()
    twice = rows[rows.duplicated([subj_col, rater_col])]
    if len(twice):
        subject, rater = twice.iloc[0][subj_col], twice.iloc[0][rater_col]
        raise ValueError(
            f"{len(twice)} row(s) give more than one score of a rater for a subject, "
            f"first for subj {subject}, rater {rater}. Keep one row for each pair."
        )
    return rows.pivot(index=subj_col, columns=rater_col, values=score_col).to_numpy()


# EOF
