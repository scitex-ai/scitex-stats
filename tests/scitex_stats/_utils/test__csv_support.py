#!/usr/bin/env python3
"""Tests for seaborn-style data= parameter support in scitex.stats."""

import logging
import os
import tempfile
from io import StringIO

import numpy as np
import pandas as pd
import pytest

from scitex_stats._utils._csv_support import (
    _load_file,
    detect_separator,
    resolve_columns,
    resolve_groups,
)


@pytest.mark.parametrize("sep", [";", None])
def test_load_file_reads_stringio_from_current_position(sep):
    # Arrange
    stream = StringIO("preamble\ngroup;value\nNA;3\ncontrol;4\n")
    stream.readline()

    # Act
    frame = _load_file(stream, sep=sep, labels=["group"])

    # Assert
    assert frame.to_dict("list") == {"group": ["NA", "control"], "value": [3, 4]}


@pytest.fixture
def paired_column_source(tmp_path):
    """Keep DataFrame/CSV source arrangement outside the shared test intent."""

    def select_source(frame, source_kind):
        if source_kind == "csv":
            source = tmp_path / "paired.csv"
            frame.to_csv(source, index=False)
            return source
        return frame

    return select_source


@pytest.mark.parametrize("source_kind", ["dataframe", "csv"])
@pytest.mark.parametrize(
    "engine_name",
    [
        "test_ttest_rel",
        "test_wilcoxon",
        "test_pearson",
        "test_spearman",
        "test_kendall",
    ],
)
def test_paired_columns_keep_original_observation_positions(
    engine_name, source_kind, tmp_path, paired_column_source
):
    # Arrange
    import scitex_stats

    x = np.array([9, np.nan, 8, 4, 7, 3, 6, 2, 5], dtype=float)
    y = np.array([1, 20, np.nan, 2, 3, 8, 4, 9, 7], dtype=float)
    frame = pd.DataFrame({"before": x, "after": y}, index=[7, 2, 2, 9, 4, 6, 1, 3, 0])
    source = paired_column_source(frame, source_kind)
    engine = getattr(scitex_stats, engine_name)
    expected = engine(x, y)
    # Act
    actual = engine("before", "after", data=source)
    # Assert
    assert actual == expected


@pytest.mark.parametrize("engine_name", ["test_ttest_ind", "test_mannwhitneyu"])
def test_unpaired_columns_keep_independent_missing_value_removal(engine_name):
    # Arrange
    import scitex_stats

    frame = pd.DataFrame({"x": [1, np.nan, 3, 4, 7, 9], "y": [8, 2, np.nan, 5, 6, 10]})
    engine = getattr(scitex_stats, engine_name)
    expected = engine(frame["x"].dropna().to_numpy(), frame["y"].dropna().to_numpy())
    # Act
    actual = engine("x", "y", data=frame)
    # Assert
    assert actual == expected


def test_preserve_rows_keeps_missing_positions_for_joint_mask():
    # Arrange
    frame = pd.DataFrame({"x": [1, np.nan, 3], "y": [4, 5, np.nan]})
    expected = frame.to_numpy()
    # Act
    actual = resolve_columns(frame, preserve_rows=True, x="x", y="y")
    observed = np.column_stack([actual["x"], actual["y"]])
    # Assert
    assert observed.shape == expected.shape and np.array_equal(
        observed, expected, equal_nan=True
    )


def test_preserve_rows_retains_non_column_array_identity():
    # Arrange
    frame = pd.DataFrame({"y": [4, 5, np.nan]})
    x = np.array([1, np.nan, 3])
    # Act
    actual = resolve_columns(frame, preserve_rows=True, x=x, y="y")
    # Assert
    assert actual["x"] is x


def test_preserve_rows_keeps_existing_staggered_missingness_fixture(df_with_nan):
    # Arrange
    expected = df_with_nan[["x", "y"]].to_numpy()
    # Act
    actual = resolve_columns(df_with_nan, preserve_rows=True, x="x", y="y")
    observed = np.column_stack([actual["x"], actual["y"]])
    # Assert
    assert observed.shape == expected.shape and np.array_equal(
        observed, expected, equal_nan=True
    )


def test_preserve_rows_keeps_true_zeros_and_original_order():
    # Arrange
    frame = pd.DataFrame({"x": [0.0, 3.0, np.nan, 1.0], "y": [2.0, 0.0, 5.0, 4.0]})
    expected = frame.to_numpy()
    # Act
    actual = resolve_columns(frame, preserve_rows=True, x="x", y="y")
    observed = np.column_stack([actual["x"], actual["y"]])
    # Assert
    assert observed.shape == expected.shape and np.array_equal(
        observed, expected, equal_nan=True
    )


def _skip_without_scitex_io():
    """Skip test if scitex_io is not available."""
    try:
        import scitex_io  # noqa: F401
    except ImportError:
        pytest.skip("scitex_io not available")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_df():
    """DataFrame with two numeric columns and a group column."""
    np.random.seed(42)
    return pd.DataFrame(
        {
            "before": np.random.normal(100, 10, 30),
            "after": np.random.normal(105, 10, 30),
            "score": np.concatenate(
                [
                    np.random.normal(100, 10, 10),
                    np.random.normal(110, 10, 10),
                    np.random.normal(120, 10, 10),
                ]
            ),
            "group": ["A"] * 10 + ["B"] * 10 + ["C"] * 10,
        }
    )


@pytest.fixture
def csv_path(sample_df):
    """Write sample_df to a temporary CSV and return its path."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        sample_df.to_csv(f.name, index=False)
        yield f.name
    os.unlink(f.name)


@pytest.fixture
def df_with_nan():
    """DataFrame containing NaN values."""
    return pd.DataFrame(
        {
            "x": [1.0, 2.0, np.nan, 4.0, 5.0],
            "y": [10.0, np.nan, 30.0, 40.0, 50.0],
        }
    )


# ---------------------------------------------------------------------------
# resolve_columns tests
# ---------------------------------------------------------------------------


class TestResolveColumns:
    def test_two_columns_resolved(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before", y="after")
        # Assert
        assert "x" in resolved

    def test_two_columns_resolved_2(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before", y="after")
        # Assert
        assert "y" in resolved

    def test_two_columns_ndarray_resolved(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before", y="after")
        # Assert
        assert isinstance(resolved["x"], np.ndarray)

    def test_two_columns_resolved_3(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before", y="after")
        # Assert
        assert len(resolved["x"]) == 30

    def test_single_column_resolved(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before")
        # Assert
        assert "x" in resolved

    def test_single_column_resolved_2(self, sample_df):
        # Arrange
        # Act
        resolved = resolve_columns(sample_df, x="before")
        # Assert
        assert len(resolved["x"]) == 30

    def test_csv_path_ndarray_resolved(self, csv_path):
        # Arrange
        _skip_without_scitex_io()
        # Act
        resolved = resolve_columns(csv_path, x="before", y="after")
        # Assert
        assert isinstance(resolved["x"], np.ndarray)

    def test_csv_path_resolved(self, csv_path):
        # Arrange
        _skip_without_scitex_io()
        # Act
        resolved = resolve_columns(csv_path, x="before", y="after")
        # Assert
        assert len(resolved["x"]) == 30

    def test_missing_column_raises(self, sample_df):
        # Arrange
        # Act
        # Assert
        with pytest.raises(ValueError, match="Column 'nonexistent' not found"):
            resolve_columns(sample_df, x="nonexistent")

    def test_nan_dropped_resolved(self, df_with_nan):
        # Arrange
        # Act
        resolved = resolve_columns(df_with_nan, x="x")
        # Assert
        assert len(resolved["x"]) == 4

    def test_nan_dropped_any_isnan_resolved(self, df_with_nan):
        # Arrange
        # Act
        resolved = resolve_columns(df_with_nan, x="x")
        # Assert
        assert not np.isnan(resolved["x"]).any()

    def test_passthrough_non_string_array_equal_resolved(self, sample_df):
        # Arrange
        arr = np.array([1, 2, 3])
        # Act
        resolved = resolve_columns(sample_df, x=arr, y="after")
        # Assert
        assert np.array_equal(resolved["x"], arr)

    def test_passthrough_non_string_ndarray_resolved(self, sample_df):
        # Arrange
        arr = np.array([1, 2, 3])
        # Act
        resolved = resolve_columns(sample_df, x=arr, y="after")
        # Assert
        assert isinstance(resolved["y"], np.ndarray)


# ---------------------------------------------------------------------------
# resolve_groups tests
# ---------------------------------------------------------------------------


class TestResolveGroups:
    def test_basic_split_groups(self, sample_df):
        # Arrange
        # Act
        groups, names = resolve_groups(sample_df, "score", "group")
        # Assert
        assert len(groups) == 3

    def test_basic_split_names(self, sample_df):
        # Arrange
        # Act
        groups, names = resolve_groups(sample_df, "score", "group")
        # Assert
        assert names == ["A", "B", "C"]

    def test_basic_split_all_ndarray_groups(self, sample_df):
        # Arrange
        # Act
        groups, names = resolve_groups(sample_df, "score", "group")
        # Assert
        assert all(isinstance(g, np.ndarray) for g in groups)

    def test_two_groups_case_1(self, sample_df):
        # Arrange
        df2 = sample_df[sample_df["group"].isin(["A", "B"])]
        # Act
        groups, names = resolve_groups(df2, "score", "group")
        # Assert
        assert len(groups) == 2

    def test_two_groups_names(self, sample_df):
        # Arrange
        df2 = sample_df[sample_df["group"].isin(["A", "B"])]
        # Act
        groups, names = resolve_groups(df2, "score", "group")
        # Assert
        assert names == ["A", "B"]

    def test_csv_path_groups(self, csv_path):
        # Arrange
        _skip_without_scitex_io()
        # Act
        groups, names = resolve_groups(csv_path, "score", "group")
        # Assert
        assert len(groups) == 3

    def test_missing_value_col_raises(self, sample_df):
        # Arrange
        # Act
        # Assert
        with pytest.raises(ValueError, match="value_col 'bad'"):
            resolve_groups(sample_df, "bad", "group")

    def test_missing_group_col_raises(self, sample_df):
        # Arrange
        # Act
        # Assert
        with pytest.raises(ValueError, match="group_col 'bad'"):
            resolve_groups(sample_df, "score", "bad")


# ---------------------------------------------------------------------------
# Integration tests: test functions with data= parameter
# ---------------------------------------------------------------------------


class TestTwoSampleDataParam:
    """Test data= parameter on two-sample (x, y) test functions."""

    def test_ttest_ind_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_ttest_ind

        # Act
        result = test_ttest_ind(x="before", y="after", data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_ttest_rel_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_ttest_rel

        # Act
        result = test_ttest_rel(x="before", y="after", data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_pearson_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_pearson

        # Act
        result = test_pearson(x="before", y="after", data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_mannwhitneyu_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_mannwhitneyu

        # Act
        result = test_mannwhitneyu(x="before", y="after", data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_csv_path_as_data(self, csv_path):
        # Arrange
        _skip_without_scitex_io()
        from scitex_stats import test_ttest_ind

        # Act
        result = test_ttest_ind(x="before", y="after", data=csv_path)
        # Assert
        assert "pvalue" in result

    def test_backward_compat_arrays(self, sample_df):
        # Arrange
        from scitex_stats import test_ttest_ind

        # Act
        result = test_ttest_ind(sample_df["before"].values, sample_df["after"].values)
        # Assert
        assert "pvalue" in result


class TestOneSampleDataParam:
    """Test data= parameter on one-sample (x) test functions."""

    def test_shapiro_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_shapiro

        # Act
        result = test_shapiro(x="before", data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_ttest_1samp_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_ttest_1samp

        # Act
        result = test_ttest_1samp(x="before", popmean=100, data=sample_df)
        # Assert
        assert "pvalue" in result

    def test_backward_compat_array(self, sample_df):
        # Arrange
        from scitex_stats import test_shapiro

        # Act
        result = test_shapiro(sample_df["before"].values)
        # Assert
        assert "pvalue" in result


class TestMultiGroupDataParam:
    """Test data= parameter on multi-group (groups) test functions."""

    def test_anova_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_anova

        # Act
        result = test_anova(data=sample_df, value_col="score", group_col="group")
        # Assert
        assert "pvalue" in result

    def test_kruskal_with_data(self, sample_df):
        # Arrange
        from scitex_stats import test_kruskal

        # Act
        result = test_kruskal(data=sample_df, value_col="score", group_col="group")
        # Assert
        assert "pvalue" in result

    def test_anova_backward_compat(self, sample_df):
        # Arrange
        from scitex_stats import test_anova

        groups = [
            sample_df[sample_df["group"] == g]["score"].values for g in ["A", "B", "C"]
        ]
        # Act
        result = test_anova(groups)
        # Assert
        assert "pvalue" in result


# ---------------------------------------------------------------------------
# Separator estimation + loading (operator 2026-10-24)
# ---------------------------------------------------------------------------


class TestDetectSeparator:
    def test_comma_delimiter_detected(self):
        # Arrange
        text = "a,b\n1,2\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","

    def test_tab_beats_comma(self):
        # Arrange
        text = "a\tb,c\n1\t2,3\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == "\t"

    def test_semicolon_delimiter_detected(self):
        # Arrange
        text = "a;b\n1;10\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ";"

    def test_pipe_delimiter_detected(self):
        # Arrange
        text = "a|b\n1|10\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == "|"

    def test_space_table_detected(self):
        # Arrange
        text = "a b\n1 10\n2 20\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == " "

    def test_prose_cells_keep_comma(self):
        # Arrange
        text = "city,note\nNew York,NY\nBoston,MA\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","

    def test_trailing_space_single_column_stays_comma(self):
        # Arrange
        text = "a\n1 \n2\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","

    def test_ragged_space_falls_back_to_comma(self):
        # Arrange
        text = "a b c\n1 2\n3 4 5\n"
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","

    def test_tsv_filename_keeps_tab_contract(self):
        # Arrange
        text = "a b\n1 2\n"
        # Act
        observed = detect_separator(text, filename="data.tsv")
        # Assert
        assert observed == "\t"

    def test_quoted_header_comma_does_not_override_semicolon(self):
        # Arrange: punctuation belongs to the column name, not the delimiter.
        text = '"signal, mean";reference\n"1";"10"\n"2";"20"\n'
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ";"

    def test_quoted_header_tab_does_not_override_comma(self):
        # Arrange
        text = '"signal\tmean",reference\n1,10\n2,20\n'
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","

    def test_empty_sample_falls_back_to_comma(self):
        # Arrange
        text = ""
        # Act
        observed = detect_separator(text)
        # Assert
        assert observed == ","


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return str(path)


class TestLoadFileSep:
    def test_semicolon_file_resolves_first_column(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "s.csv", "x;y\n1;10\n2;20\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["x"]) == [1, 2]

    def test_semicolon_file_resolves_second_column(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "s.csv", "x;y\n1;10\n2;20\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["y"]) == [10, 20]

    def test_pipe_file_resolves_first_column(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "p.csv", "x|y\n1|10\n2|20\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["x"]) == [1, 2]

    def test_space_table_resolves_first_column(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "w.csv", "x y\n1 10\n2 20\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["x"]) == [1, 2]

    def test_space_table_resolves_second_column(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "w.csv", "x y\n1 10\n2 20\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["y"]) == [10, 20]

    def test_tab_without_extension_resolves_columns(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "t.txt", "x\ty\n1\t10\n2\t20\n")
        # Act
        frame = _load_file(path)
        # Assert
        assert list(frame.columns) == ["x", "y"]

    def test_tsv_extension_keeps_tab(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "t.tsv", "x\ty\n1\t10\n")
        # Act
        resolved = resolve_columns(path, x="x", y="y")
        # Assert
        assert list(resolved["x"]) == [1]

    def test_hard_sep_overrides_estimation(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "s.csv", "x;y\n1;10\n2;20\n")
        # Act
        resolved = resolve_columns(path, sep=";", x="x", y="y")
        # Assert
        assert list(resolved["y"]) == [10, 20]

    def test_wrong_hard_sep_surfaces_columns(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "s.csv", "x;y\n1;10\n")
        # Act
        # Assert
        with pytest.raises(ValueError, match="Column 'x' not found"):
            resolve_columns(path, sep=",", x="x")

    def test_resolve_groups_with_semicolon_names(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "g.csv", "score;group\n1;A\n2;B\n3;A\n")
        # Act
        groups, names = resolve_groups(path, "score", "group")
        # Assert
        assert names == ["A", "B"]

    def test_resolve_groups_with_semicolon_values(self, tmp_path):
        # Arrange
        path = _write(tmp_path, "g.csv", "score;group\n1;A\n2;B\n3;A\n")
        # Act
        groups, names = resolve_groups(path, "score", "group")
        # Assert
        assert [list(g) for g in groups] == [[1, 3], [2]]


if __name__ == "__main__":
    pytest.main([os.path.abspath(__file__)])


def test_quoted_semicolon_file_preserves_named_numeric_columns(tmp_path):
    # Arrange
    path = tmp_path / "quoted.csv"
    path.write_text('"signal, mean";reference\n"1";"10"\n"2";"20"\n')
    # Act
    columns = resolve_columns(str(path), x="signal, mean", y="reference")
    # Assert
    assert (columns["x"].tolist(), columns["y"].tolist()) == ([1.0, 2.0], [10.0, 20.0])


@pytest.mark.parametrize("separator", [",", "\t", ";", "|"])
def test_detect_separator_uses_records_not_misleading_header_punctuation(separator):
    # Arrange
    text = (
        "label, description"
        + separator
        + "value\ncontrol"
        + separator
        + "1\ncase"
        + separator
        + "2\n"
    )
    # Act
    actual = detect_separator(text)
    # Assert
    assert actual == separator


def test_ambiguous_separator_requires_explicit_choice(tmp_path):
    # Arrange
    path = tmp_path / "ambiguous.csv"
    path.write_text("a,b;c\n1,2;3\n4,5;6\n")
    error = None
    # Act
    try:
        _load_file(str(path))
    except ValueError as observed:
        error = observed
    # Assert
    assert isinstance(error, ValueError) and "Ambiguous separator" in str(error)


def test_explicit_separator_resolves_ambiguous_input(tmp_path):
    # Arrange
    path = tmp_path / "ambiguous.csv"
    path.write_text("a,b;c\n1,2;3\n4,5;6\n")
    # Act
    frame = _load_file(str(path), sep=";")
    # Assert
    assert list(frame["c"]) == [3, 6]


def test_quoted_whitespace_labels_and_bom_keep_numeric_columns(tmp_path):
    # Arrange
    path = tmp_path / "quoted.txt"
    path.write_text('\ufefflabel value\n"control one"   1\n"case two"   2\n')
    # Act
    frame = _load_file(str(path))
    # Assert
    assert frame["label"].tolist() == ["control one", "case two"] and frame[
        "value"
    ].tolist() == [1, 2]


@pytest.mark.parametrize("name", ["None", "NA", "null"])
def test_a_group_with_a_name_that_pandas_reads_as_missing_is_kept(tmp_path, name):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text(f"value,treatment\n1,{name}\n2,{name}\n5,Drug\n6,Drug\n")
    # Act
    groups, names = resolve_groups(path, "value", "treatment")
    # Assert
    assert dict(zip(names, map(list, groups))) == {name: [1, 2], "Drug": [5, 6]}


@pytest.mark.parametrize("cell", ["None", "NA", "null", ""])
def test_the_same_words_stay_missing_in_the_value_column(tmp_path, cell):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text(f"value,treatment\n1,None\n{cell},None\n5,Drug\n6,Drug\n")
    # Act
    groups, names = resolve_groups(path, "value", "treatment")
    # Assert
    assert dict(zip(names, map(list, groups))) == {"None": [1], "Drug": [5, 6]}


def test_a_row_with_an_empty_group_cell_belongs_to_no_group(tmp_path):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text("value,treatment\n1,None\n2,\n5,Drug\n6,Drug\n")
    # Act
    _, names = resolve_groups(path, "value", "treatment")
    # Assert
    assert names == ["Drug", "None"]


def test_numbered_groups_keep_their_numeric_order(tmp_path):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text("value,dose\n1,10\n2,2\n5,1\n")
    # Act
    _, names = resolve_groups(path, "value", "dose")
    # Assert
    assert names == ["1", "2", "10"]


def test_numbered_groups_beside_a_group_named_none_keep_their_names(tmp_path):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text("value,dose\n1,10\n2,2\n5,None\n")
    # Act
    _, names = resolve_groups(path, "value", "dose")
    # Assert
    assert names == ["10", "2", "None"]


def test_kruskal_of_a_file_counts_the_group_named_none(tmp_path):
    # Arrange
    from scitex_stats.tests.nonparametric import test_kruskal as kruskal

    path = tmp_path / "long.csv"
    rows = [(v + 10 * k, g) for k, g in enumerate(["None", "A", "B"]) for v in range(5)]
    path.write_text("value,treatment\n" + "".join(f"{v},{g}\n" for v, g in rows))
    # Act
    result = kruskal(data=str(path), value_col="value", group_col="treatment")
    # Assert
    assert result["n_groups"] == 3


def test_a_word_for_missing_read_as_a_group_is_named_in_a_warning(tmp_path, caplog):
    """R writes NA for a missing group, so the reader has to hear about it."""
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text("value,treatment\n1,NA\n2,NA\n3,\n5,Drug\n6,Drug\n")
    # Act
    resolve_groups(path, "value", "treatment")
    # Assert
    assert [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING] == [
        "Column 'treatment': 'NA' in 2 row(s) is read as the name of a group; "
        "leave the cell empty if the group is missing."
    ]


def test_an_empty_group_cell_alone_gives_no_warning(tmp_path, caplog):
    # Arrange
    path = tmp_path / "long.csv"
    path.write_text("value,treatment\n1,None of these\n3,\n5,Drug\n6,Drug\n")
    # Act
    resolve_groups(path, "value", "treatment")
    # Assert
    assert caplog.records == []


_TEXT_BAR = "=" * 80
_TEXT_FOOTER = (
    f"\n\n{_TEXT_BAR}\nGenerated by SciTeX Stats | 2026-12-31 18:05:00\n"
    f"Professional Statistical Analysis Framework for Scientific Computing\n{_TEXT_BAR}\n"
)


@pytest.mark.parametrize(
    ("extension", "separator", "footer"),
    [
        ("csv", ",", "# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"),
        ("tsv", "\t", _TEXT_FOOTER),
        ("txt", "\t", _TEXT_FOOTER),
    ],
)
def test_load_legacy_signed_table_preserves_numeric_values(
    tmp_path, extension, separator, footer
):
    # Arrange
    path = tmp_path / f"legacy.{extension}"
    path.write_text(
        f"statistic{separator}n\n2.5{separator}12\n\n{footer}", encoding="utf-8"
    )

    # Act
    actual = _load_file(path)

    # Assert
    assert (actual.to_dict("records"), [dtype.kind for dtype in actual.dtypes]) == (
        [{"statistic": 2.5, "n": 12}],
        ["f", "i"],
    )


def test_load_legacy_csv_with_carriage_return_records(tmp_path):
    # Arrange
    path = tmp_path / "legacy.csv"
    path.write_bytes(
        b"statistic,n\r2.5,12\r\n# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"
    )

    # Act
    actual = _load_file(path)

    # Assert
    assert (actual.to_dict("records"), [dtype.kind for dtype in actual.dtypes]) == (
        [{"statistic": 2.5, "n": 12}],
        ["f", "i"],
    )


@pytest.mark.parametrize(
    ("extension", "separator", "footer"),
    [
        ("csv", ",", "\n# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"),
        ("tsv", "\t", f"\n{_TEXT_FOOTER}"),
        ("txt", "\t", f"\n{_TEXT_FOOTER}"),
    ],
)
def test_legacy_append_recovers_both_numeric_records(
    tmp_path, extension, separator, footer
):
    # Arrange
    path = tmp_path / f"appended.{extension}"
    path.write_text(
        f"statistic{separator}n\n2.5{separator}12\n{footer}3.5{separator}13\n{footer}",
        encoding="utf-8",
    )

    # Act
    actual = _load_file(path)

    # Assert
    assert (actual.to_dict("records"), [dtype.kind for dtype in actual.dtypes]) == (
        [{"statistic": 2.5, "n": 12}, {"statistic": 3.5, "n": 13}],
        ["f", "i"],
    )


def test_load_legacy_csv_keeps_na_group_label(tmp_path):
    # Arrange
    path = tmp_path / "legacy.csv"
    path.write_text(
        "value,group\n1,NA\n2,# Control\n\n"
        "# Generated by SciTeX Stats | 2026-12-31 18:05:00\n",
        encoding="utf-8",
    )

    # Act
    actual = _load_file(path, labels=["group"])

    # Assert
    assert actual.to_dict("records") == [
        {"value": 1, "group": "NA"},
        {"value": 2, "group": "# Control"},
    ]


def test_load_keeps_literal_signature_in_quoted_data(tmp_path):
    # Arrange
    path = tmp_path / "quoted.csv"
    label = "note\n\n# Generated by SciTeX Stats | 2026-12-31 18:05:00"
    path.write_text(f'value,label\n1,"{label}"\n', encoding="utf-8")

    # Act
    actual = _load_file(path)

    # Assert
    assert actual.to_dict("records") == [{"value": 1, "label": label}]


def test_legacy_append_preserves_quoted_signature_like_text(tmp_path):
    # Arrange
    path = tmp_path / "quoted-append.csv"
    footer = "\n# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"
    label = f"note\n{footer}continues"
    path.write_text(
        f'value,label\n1,"{label}"\n{footer}2,control\n{footer}', encoding="utf-8"
    )

    # Act
    actual = _load_file(path, sep=",")

    # Assert
    assert actual.to_dict("records") == [
        {"value": 1, "label": label},
        {"value": 2, "label": "control"},
    ]


def test_legacy_append_keeps_ambiguous_single_column_records(tmp_path):
    # Arrange
    path = tmp_path / "single-column.csv"
    signature = "# Generated by SciTeX Stats | 2026-12-31 18:05:00"
    path.write_text(
        f"label\none\n\n{signature}\ntwo\n\n{signature}\n", encoding="utf-8"
    )

    # Act
    actual = _load_file(path, sep=",")

    # Assert
    assert actual["label"].tolist() == ["one", signature, "two"]


def test_legacy_append_respects_explicit_non_default_separator(tmp_path):
    # Arrange
    path = tmp_path / "semicolon.csv"
    footer = "\n# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"
    label = f"note\n{footer}continued, label"
    path.write_text(f'name,code;label\na,b;"{label}"\n{footer}', encoding="utf-8")

    # Act
    actual = _load_file(path, sep=";")

    # Assert
    assert actual.to_dict("records") == [{"name,code": "a,b", "label": label}]


def test_legacy_append_recovers_records_when_first_write_used_bare_cr(tmp_path):
    # Arrange
    path = tmp_path / "mixed-endings.csv"
    footer = b"\n# Generated by SciTeX Stats | 2026-12-31 18:05:00\n"
    path.write_bytes(b"x,y\r1,2\r" + footer + b"3,4\n" + footer)

    # Act
    actual = _load_file(path)

    # Assert
    assert actual.to_dict("records") == [{"x": 1, "y": 2}, {"x": 3, "y": 4}]
