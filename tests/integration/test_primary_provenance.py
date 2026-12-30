"""The report's primary result uses the same comparison identity as the API."""

import numpy as np
import pytest

from scitex_stats import run_test
from scitex_stats.reporting._pdf import build_report

GROUPS = [
    [5.1, 4.9, 5.6, 5.8, 6.0, 5.4, 5.2, 5.7],
    [6.3, 6.8, 6.1, 7.0, 6.6, 6.9, 6.4, 7.2],
    [5.9, 6.2, 6.0, 5.8, 6.4, 6.1],
]


@pytest.mark.parametrize("test", ["ttest_welch", "welch_anova"])
def test_report_primary_fingerprints_match_the_standard_two_sided_calculation(test):
    # Arrange
    groups = GROUPS[:2] if test == "ttest_welch" else GROUPS
    names = ["Control", "Drug A", "Drug B"][: len(groups)]
    kwargs = (
        {"data": groups[0], "data2": groups[1]}
        if len(groups) == 2
        else {"groups": groups}
    )
    expected = run_test(test, group_names=names, embed_inputs=False, **kwargs)[
        "provenance"
    ]
    # Act
    summary = build_report(groups, "between", group_names=names)["summary"]
    provenance = summary.get("primary_provenance", {})
    # Assert
    assert (
        summary["primary_test"],
        provenance.get("input_sha256"),
        provenance.get("result_sha256"),
        set(provenance),
    ) == (
        test,
        expected["input_sha256"],
        expected["result_sha256"],
        {"input_sha256", "result_sha256"},
    )


def test_report_result_fingerprint_differs_from_the_one_sided_calculation():
    # Arrange
    names = ["Control", "Drug A"]
    one_sided = run_test(
        "ttest_welch",
        *GROUPS[:2],
        group_names=names,
        alternative="less",
        embed_inputs=False,
    )["provenance"]
    # Act
    primary = build_report(GROUPS[:2], "between", group_names=names)["summary"].get(
        "primary_provenance", {}
    )
    # Assert
    assert (
        primary.get("input_sha256") == one_sided["input_sha256"],
        primary.get("result_sha256") not in (None, one_sided["result_sha256"]),
    ) == (True, True)


def test_repeated_measures_report_pvalue_matches_fingerprint_at_requested_alpha():
    # Arrange
    rng = np.random.default_rng(5)
    observations = rng.normal(0, [1, 1, 1.6], size=(25, 3)) + [0, 0.3, 0.6]
    names = ["Baseline", "Week 1", "Week 2"]
    alpha = 0.1
    expected = run_test(
        "anova_rm", groups=observations.T.tolist(), group_names=names, alpha=alpha
    )
    # Act
    summary = build_report(observations, "within", group_names=names, alpha=alpha)[
        "summary"
    ]
    # Assert
    assert (
        summary["primary_test"],
        summary["primary_pvalue"],
        summary["primary_provenance"]["result_sha256"],
    ) == (
        "anova_rm",
        expected["pvalue"],
        expected["provenance"]["result_sha256"],
    )
