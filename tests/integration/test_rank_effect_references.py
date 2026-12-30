"""Independent p-value and effect-size references for the five rank tests."""

import csv
import json
from itertools import zip_longest

import numpy as np
import pandas as pd
import pingouin as pg
import pytest
import statsmodels.formula.api as smf
from click.testing import CliRunner
from scipy import stats
from statsmodels.stats.nonparametric import rank_compare_2indep

import scitex_stats as ss
from scitex_stats._cli import main
from scitex_stats._utils._apa import apa_render

X, Y = [1, 1, 2, 6], [1, 3, 4, 5, 5]
FIELDS = ("pvalue", "effect_size")


def test_rank_results_do_not_claim_a_median_difference(tmp_path):
    # Arrange
    x = [-8] * 7 + [0] * 8
    y = [0] * 8 + [8] * 7
    z = [0] * 15
    # Act
    mann_whitney = _run_cli(
        tmp_path, "mannwhitneyu", {"x": x, "y": y}, "--x", "x", "--y", "y"
    )
    kruskal = ss.run_test("kruskal", groups=[x, y, z])
    # Assert
    assert (
        np.median(x),
        np.median(y),
        mann_whitney["significant"],
        mann_whitney["H0"],
        mann_whitney["recommendation"],
        kruskal["H0"],
    ) == (
        0,
        0,
        True,
        "x and y follow the same distribution",
        "The test detected a significant rank difference between x and y.",
        "All groups follow the same distribution",
    )


def _run_cli(tmp_path, name, columns, *options):
    path = tmp_path / "observations.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip_longest(*columns.values(), fillvalue=""))
    result = CliRunner().invoke(main, ["tests", "execute", name, str(path), *options])
    if result.exit_code:
        raise RuntimeError(result.output)
    return json.loads(result.stdout)


@pytest.mark.parametrize("alternative", ["two-sided", "greater", "less"])
def test_brunner_munzel_matches_directional_p_and_superiority(tmp_path, alternative):
    # Arrange
    reference = rank_compare_2indep(X, Y)
    side = {"greater": "larger", "less": "smaller"}.get(alternative, alternative)
    pvalue = reference.test_prob_superior(alternative=side).pvalue
    superiority = reference.prob1
    fields = (*FIELDS, "effect_size_secondary")
    expected = pytest.approx((pvalue, superiority, 2 * superiority - 1))
    # Act
    direct = ss.test_brunner_munzel(X, Y, alternative=alternative)
    cli = _run_cli(
        tmp_path,
        "brunner_munzel",
        {"x": X, "y": Y},
        "--x",
        "x",
        "--y",
        "y",
        "--alternative",
        alternative,
    )
    # Assert
    assert [tuple(row[key] for key in fields) for row in [direct, cli]] == [
        expected
    ] * 2


def test_brunner_munzel_reports_half_credit_for_ties_in_apa(tmp_path):
    # Arrange
    strict = sum(x > y for x in X for y in Y)
    ties = sum(x == y for x in X for y in Y)
    expected = (strict + 0.5 * ties) / (len(X) * len(Y))
    # Act
    result = _run_cli(
        tmp_path, "brunner_munzel", {"x": X, "y": Y}, "--x", "x", "--y", "y"
    )
    # Assert
    summary = result["apa"]["plain"]
    effect_row = next(
        row for row in result["apa"]["table"] if row["key"] == "effect_size"
    )
    assert (
        result["effect_size"],
        result["effect_size_metric"],
        "P(X > Y) + 0.5 P(X = Y) = .35" in summary,
        effect_row["label_plain"],
    ) == (
        pytest.approx(expected),
        "P(X>Y)",
        True,
        "Effect size (P(X > Y) + 0.5 P(X = Y))",
    )


def test_brunner_munzel_apa_keeps_legacy_strict_probability_label():
    # Arrange
    strict = sum(x > y for x in X for y in Y) / (len(X) * len(Y))
    legacy = ss.test_brunner_munzel(X, Y) | {
        "effect_size": strict,
        "H0": "P(x > y) = 0.5",
    }
    # Act
    summary = apa_render(legacy)["plain"]
    # Assert
    assert "P(X > Y) = .30" in summary


def test_mann_whitney_matches_pingouin_on_tied_ranks(tmp_path):
    # Arrange
    reference = pg.mwu(X, Y).iloc[0]
    expected = pytest.approx(
        (reference.get("p_val", reference.get("p-val")), reference["RBC"])
    )
    # Act
    direct = ss.test_mannwhitneyu(X, Y)
    cli = _run_cli(tmp_path, "mannwhitneyu", {"x": X, "y": Y}, "--x", "x", "--y", "y")
    # Assert
    assert [tuple(row[key] for key in FIELDS) for row in [direct, cli]] == [
        expected
    ] * 2


@pytest.mark.parametrize(
    ("alternative", "center"),
    [
        ("two-sided", "about zero"),
        ("greater", "with center ≤ 0"),
        ("less", "with center ≥ 0"),
    ],
)
def test_wilcoxon_matches_p_and_signed_effect_with_ties_and_zeros(
    tmp_path, alternative, center
):
    # Arrange
    differences = [-2, -2, 0, 1, 2, 4]
    zeros = [0] * len(differences)
    pvalue = stats.wilcoxon(differences, alternative=alternative).pvalue
    # The package reports the sign of x − y regardless of the alternative.
    effect = pg.wilcoxon(differences)["RBC"].iloc[0]
    expected = pytest.approx((pvalue, effect))
    null_description = f"The distribution of before - after is symmetric {center}"
    # Act
    direct = ss.test_wilcoxon(differences, zeros, alternative=alternative)
    cli = _run_cli(
        tmp_path,
        "wilcoxon",
        {"x": differences, "y": zeros},
        "--x",
        "x",
        "--y",
        "y",
        "--alternative",
        alternative,
    )
    # Assert
    assert [
        (row["H0"], tuple(row[key] for key in FIELDS)) for row in [direct, cli]
    ] == [(null_description, expected)] * 2


def test_wilcoxon_with_no_nonzero_differences_has_no_rank_effect(tmp_path):
    # Arrange
    sample = [1, 2, 2]
    # Dropping the zero shifts leaves no ranks. Every permutation has W = 0.
    # Act
    direct = ss.test_wilcoxon(sample, sample)
    cli = _run_cli(
        tmp_path, "wilcoxon", {"x": sample, "y": sample}, "--x", "x", "--y", "y"
    )
    # Assert
    assert (
        np.isnan(direct["effect_size"])
        and cli["effect_size"] is None
        and direct["statistic"] == cli["statistic"] == 0
        and direct["pvalue"] == cli["pvalue"] == 1
    )


def test_kruskal_matches_adjusted_rank_r_squared_and_labels_eta_squared(tmp_path):
    # Arrange
    groups = [[1, 1, 2], [2, 3, 4], [3, 4, 5, 5]]
    frame = pd.DataFrame(
        {
            "score": np.concatenate(groups),
            "group": np.repeat(np.arange(3), [len(g) for g in groups]),
        }
    )
    eta = (
        smf.ols("rank ~ C(group)", data=frame.assign(rank=stats.rankdata(frame.score)))
        .fit()
        .rsquared_adj
    )
    reference = pg.kruskal(data=frame, dv="score", between="group").iloc[0]
    expected = pytest.approx((reference.get("p_unc", reference.get("p-unc")), eta))
    # Act
    direct = ss.test_kruskal(groups)
    cli = _run_cli(tmp_path, "kruskal", dict(zip("xyz", groups)), "--groups", "x,y,z")
    # Assert
    assert all(
        tuple(row[key] for key in FIELDS) == expected
        and row["effect_size_metric"] == "eta-squared"
        for row in [direct, cli]
    )


def test_kruskal_all_singletons_has_no_adjusted_rank_effect(tmp_path):
    # Arrange
    groups = [[1], [2], [3]]
    pvalue = stats.kruskal(*groups).pvalue
    # Act
    direct = ss.test_kruskal(groups)
    cli = _run_cli(tmp_path, "kruskal", dict(zip("xyz", groups)), "--groups", "x,y,z")
    # Assert
    assert (
        np.isnan(direct["effect_size"])
        and cli["effect_size"] is None
        and direct["pvalue"] == cli["pvalue"] == pytest.approx(pvalue)
    )


def test_friedman_matches_pingouin_on_tied_subjects(tmp_path):
    # Arrange
    ratings = np.array([[1, 1, 2], [3, 1, 4], [1, 1, 1], [4, 2, 3], [2, 2, 4]])
    reference = pg.friedman(pd.DataFrame(ratings)).iloc[0]
    expected = pytest.approx(
        (reference.get("p_unc", reference.get("p-unc")), reference["W"])
    )
    # Act
    direct = ss.test_friedman(ratings)
    cli = _run_cli(
        tmp_path, "friedman", dict(zip("xyz", ratings.T)), "--groups", "x,y,z"
    )
    # Assert
    assert [tuple(row[key] for key in FIELDS) for row in [direct, cli]] == [
        expected
    ] * 2
