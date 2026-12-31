---
description: |
  [TOPIC] Python API
  [DETAILS] dispatcher, 26 test_* functions, descriptives, bootstrap CIs, effect sizes, helpers.
tags: [scitex-stats-python-api, scitex-stats]
---


# Python API

```python
import scitex_stats as sst
```

## Dispatchers

| Callable | Purpose |
|---|---|
| `sst.run_test(name, data, data2)` / `sst.run_test(name, groups=[g1, g2, g3])` | Unified entry — runs a test by name/alias; 6 tests are [direct-call only](22_test-catalog.md#dispatcher-coverage) |
| `sst.recommend_tests(sst.StatContext(n_groups, sample_sizes, outcome_type, design), top_k=3)` | Pick suitable tests for a design (never looks at data) |
| `sst.recommend_test(groups, design)` | Recommend ONE primary test from the data, with the reason |
| `sst.check_applicability(groups, design)` | Decide for every test whether it applies to the data |
| `sst.run_all_applicable(groups, design)` | Run the primary test plus sensitivity analyses (never picks by p-value) |
| `sst.describe(data, funcs=None)` | Descriptive statistics of an array, as `(values, names)`; `std` divides by *n* (not *n* − 1) |
| `sst.available_tests()` | The 25 names and aliases `run_test` accepts (no `test_` prefix) |

`run_test` and every `test_*` function except `test_normality` accept
`return_as="dict"` (default) or `"dataframe"`. For other values see
[02_quick-start.md](02_quick-start.md#return_as-formats).

## Tabular file input (`data=`)

```python
sst.test_ttest_ind(x="before", y="after", data="measurements.csv")
sst.test_anova(data="groups.tsv", value_col="score", group_col="group")
```

The file separator is estimated (tab / comma / semicolon / pipe / whitespace;
`.tsv` keeps tab). The web UI offers the same Auto estimate plus a hard
Separator choice and a column picker; `resolve_columns(..., sep=";")` and the
MCP `run_test` `sep` parameter specify it programmatically.

## Saving results

```python
a, b = [5.1, 4.9, 6.2, 5.6], [6.8, 7.1, 6.4, 7.9]
result = sst.run_test("ttest_ind", data=a, data2=b)
sst.save_stats(result, "a_vs_b.stats.zip", as_zip=True)    # one result, or a list of them
one = sst.load_stats("a_vs_b.stats.zip")["comparisons"][0]
one["statistic"], one["p_value"], one["effect_size_name"], one["sample_sizes"]
# (-3.720, 0.0099, "Cohen's d", {'n_x': 4, 'n_y': 4})
```

Needs `scitex-stats[bundle]`. What a test did not give comes back as `None`:

| Key | Holds |
|---|---|
| `statistic`, `statistic_name`, `df` | the test; an F test has `df1` and `df2` instead of `df` |
| `p_value`, `pvalue_adjusted`, `correction_method` | the p-value as the test gave it, and the corrected one |
| `significant`, `formatted` | verdict and stars, of the corrected p-value when there is one |
| `effect_size`, `effect_size_name`, `ci95` | the effect size and its interval |
| `groups`, `mean_diff`, `mean_diff_ci`, `mean_diff_ci_level` | a pair of a post-hoc test, the difference and its interval |
| `sample_sizes` | under the names of the test: `n_x` and `n_y`, `n_pairs`, `n_samples` ... |

## Statistical tests (26 callables)

(26 statistical tests; `test_result_to_stats`, the bundle-I/O helper,
is not counted here.)

```python
sst.test_ttest_1samp(x, popmean=0.0)
sst.test_ttest_ind(group_a, group_b)
sst.test_ttest_rel(paired_a, paired_b)

sst.test_anova([g1, g2, g3])         # 1-way, equal variances
sst.test_welch_anova([g1, g2, g3])   # 1-way, variances may differ (the default recommendation)
sst.test_anova_2way(df, factor_a="a", factor_b="b", value="y")
sst.test_anova_rm(df, subject_col="s", condition_col="c", value_col="y")
# Always pass all three column arguments for long data. Without them, the test
# expects a wide table and can only refuse long layouts it recognizes.
# Use the same column arguments for test_friedman and test_cochran_q.
# For test_icc and test_kendalls_w use subj_col, rater_col and score_col.

sst.test_mannwhitneyu(a, b)
sst.test_wilcoxon(a, b)              # paired non-parametric
sst.test_kruskal([g1, g2, g3])
sst.test_friedman(matrix)            # subjects x conditions, not a list of groups
sst.test_brunner_munzel(a, b)

sst.test_pearson(x, y)
sst.test_spearman(x, y)
sst.test_kendall(x, y)
sst.test_theilsen(x, y)              # robust slope

sst.test_chi2(contingency)
sst.test_fisher(contingency_2x2)
sst.test_mcnemar(contingency_2x2)
sst.test_cochran_q(binary_matrix)    # subjects x conditions, 0/1

sst.test_shapiro(x)
sst.test_normality(x)                # composite
sst.test_ks_1samp(x, cdf)
sst.test_ks_2samp(a, b)

sst.test_kendalls_w(ratings)        # inter-rater agreement
sst.test_icc(ratings)               # intraclass correlation
```

See [22_test-catalog.md](22_test-catalog.md) for the categorized catalog and the
[results of 1.3.0 and earlier](22_test-catalog.md#results-of-130-and-earlier) that have to be computed again.

## Bootstrap confidence interval of a statistic

Report a median (or mean) with an uncertainty interval without reaching into
private modules or calling `scipy.stats.bootstrap` directly:

```python
res = sst.bootstrap_ci(ratios, statistic="median", confidence=0.95,
                       n_resamples=10_000, method="percentile", seed=42,
                       nan_policy="raise")
res["estimate"], res["ci_lower"], res["ci_upper"]   # point estimate + bounds
res["ci_apa"]                                       # "95% CI [0.80, 1.76]"
```

- `statistic`: `"median"`, `"mean"`, or a callable `f(x)` / `f(x, y)` (with
  `data2=`; `paired=True` resamples pairs together, e.g. a correlation).
- `method`: `"percentile"` (default), `"basic"`, `"bca"`.
- Deterministic: a fresh `numpy.random.default_rng(seed)` per call; global
  NumPy state is untouched. Same seed, same interval.
- Raises an error for fewer than 2 observations, constant input, infinite
  values, or a statistic that is non-finite on the input or any resample.
  NaNs raise an error by default. With `nan_policy="omit"`, the count of
  dropped observations is returned as `n_nan_omitted`.
- Returns a JSON-native dict (`statistic`, `estimate`, `ci_lower`,
  `ci_upper`, `ci_level`, `method`, `ci_method`, `n`, `n_resamples`, `seed`,
  `nan_policy`, `n_nan_omitted`, `ci_apa`; plus `n2`, `paired` for two
  samples) that saves as-is with `stx.io.save(res, "median_ci.json")`.

`full_report(...)` uses the same function for its bootstrap intervals.

## Effect sizes

```python
sst.effect_sizes.cohens_d(a, b)                 # float
sst.effect_sizes.cliffs_delta(a, b)             # non-parametric
sst.effect_sizes.eta_squared([g1, g2, g3])
sst.effect_size(a, b, measure="hedges_g")       # dict with value and CI
sst.effect_size(a, b, measure="glass_delta")
```

See [21_effect-sizes.md](21_effect-sizes.md) for interpretation thresholds.

## Helpers

```python
sst.p_to_stars(0.003)        # → "**"  (strict "<": 0.05 → "ns", 0.01 → "*", 0.001 → "**")
result["apa"]["plain"]       # APA line of a run_test result
sst.format_results("ttest_ind", statistic=2.45, p_value=0.021, df=28)["formatted"]
sst.correct_pvalues(pvals, method="fdr_bh")
sst.posthoc_test([g1, g2, g3], method="tukey")
# Read row["difference"] (e.g. "B - A") before you say which group is higher: tukey
# gives second minus first, games_howell and dunn first minus second.
sst.power_analysis(test_type="ttest", n=30, effect_size=0.5, alpha=0.05)
```

See [02_quick-start.md](02_quick-start.md) for end-to-end usage and
[11_workflows.md](11_workflows.md) for common patterns.
