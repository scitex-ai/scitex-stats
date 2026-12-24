"""A sample the test cannot use, or one too few, is an error, never left out silently.

Up to 1.3.0 the MCP tool ran a two-sample test on the first two of three groups, and
``run_test`` ignored ``data2`` in a one-sample test and ``groups`` beside ``data``.
"""

import asyncio

import pytest

import scitex_stats as ss
from scitex_stats._mcp._handlers._run_test import _COUNTS, run_test_handler, run_test_sync

X = [-0.2, 0.1, 0.4, 0.9, 1.5, 1.8, 2.3, 2.8]
Y = [-0.6, -0.1, 0.5, 0.7, 1.2, 1.7, 2.0, 2.5]
TOO_FEW = [(name, least - 1) for name, (least, _) in sorted(_COUNTS.items())]
TOO_MANY = [(name, most + 1) for name, (_, most) in sorted(_COUNTS.items()) if most]


@pytest.mark.parametrize("name, given", TOO_FEW + TOO_MANY)
def test_mcp_names_the_number_needed_and_given(name, given):
    # Arrange
    data = [X, Y, X, Y][:given]
    # Act
    call = lambda: run_test_sync(name, data)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=rf"^{name} needs (exactly|at least) \d .*got {given}$"):
        call()


@pytest.mark.parametrize(
    "name, columns", [("ttest_1samp", ["a", "b"]), ("ttest_ind", ["a", "b", "c"]), ("ttest_ind", ["a"])]
)
def test_mcp_refuses_a_wrong_number_of_file_columns(name, columns, tmp_path):
    # Arrange
    source = tmp_path / "samples.csv"
    source.write_text("a,b,c\n" + "".join(f"{x},{y},{x}\n" for x, y in zip(X, Y)))
    # Act
    out = asyncio.run(run_test_handler(name, data_file=str(source), columns=columns))
    # Assert
    assert (out["success"], f"got {len(columns)}" in out["error"]) == (False, True)


@pytest.mark.parametrize(
    "name, inputs",
    [
        ("ttest_ind", {"data": X, "data2": Y, "groups": [X]}),
        ("ttest_ind", {"data": X}),
        ("ttest_ind", {"groups": [X, Y, X]}),
        ("wilcoxon", {"data2": Y}),
        ("pearson", {"data": X}),
        ("ttest_1samp", {"data": X, "data2": Y}),
        ("shapiro", {}),
        ("anova", {"groups": [X]}),
        ("kruskal", {}),
        ("friedman", {"groups": [X, Y]}),
        ("chi2", {"groups": [[8, 2]]}),
    ],
)
def test_run_test_names_the_number_needed(name, inputs):
    # Arrange
    message = rf"^{name} needs (exactly|at least) \d"
    # Act
    call = lambda: ss.run_test(name, **inputs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()


@pytest.mark.parametrize(
    "name, inputs",
    [
        ("anova", {"data": X, "groups": [X, Y]}),
        ("chi2", {"data": [9, 9], "groups": [[8, 2], [1, 5]]}),
        ("ttest_ind", {"groups": [X, Y]}),
        ("ttest_1samp", {"groups": [X]}),
    ],
)
def test_run_test_refuses_a_sample_in_a_slot_it_does_not_read(name, inputs):
    # Arrange
    message = f"^{name} takes its"
    # Act
    call = lambda: ss.run_test(name, **inputs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()
