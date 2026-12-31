---
description: |
  [TOPIC] Test Catalog
  [DETAILS] parametric, nonparametric, correlation, categorical, normality, agreement.
tags: [scitex-stats-test-catalog, scitex-stats]
---


# Test Catalog (26 Tests)

## Parametric (6)

| Function | Use Case |
|----------|----------|
| `test_ttest_ind` | Independent two-sample t-test |
| `test_ttest_rel` | Paired/related samples t-test |
| `test_ttest_1samp` | One-sample t-test vs. population mean |
| `test_anova` | One-way ANOVA (3+ groups) |
| `test_welch_anova` | Welch's one-way ANOVA (variances may differ) |
| `test_anova_rm` | Repeated-measures ANOVA |
| `test_anova_2way` | Two-way ANOVA |

## Nonparametric (5)

| Function | Use Case |
|----------|----------|
| `test_brunner_munzel` | Two independent samples (no equal variance assumption) |
| `test_wilcoxon` | Paired samples (signed-rank) |
| `test_kruskal` | 3+ independent groups (Kruskal-Wallis) |
| `test_mannwhitneyu` | Two independent samples (rank-based) |
| `test_friedman` | 3+ related groups (Friedman) |

## Correlation (4)

| Function | Use Case |
|----------|----------|
| `test_pearson` | Linear correlation (parametric) |
| `test_spearman` | Monotonic correlation (rank-based) |
| `test_kendall` | Ordinal association (Kendall's tau) |
| `test_theilsen` | Robust linear regression (Theil-Sen) |

## Categorical (4)

| Function | Use Case |
|----------|----------|
| `test_chi2` | Chi-squared test of independence |
| `test_fisher` | Fisher's exact test (small samples) |
| `test_mcnemar` | McNemar's test (paired categorical) |
| `test_cochran_q` | Cochran's Q test (3+ related binary) |

## Normality (4)

| Function | Use Case |
|----------|----------|
| `test_shapiro` | Shapiro-Wilk normality test |
| `test_normality` | Combined normality assessment |
| `test_ks_1samp` | Kolmogorov-Smirnov (one-sample) |
| `test_ks_2samp` | Kolmogorov-Smirnov (two-sample) |

## Agreement (2)

| Function | Use Case |
|----------|----------|
| `test_kendalls_w` | Inter-rater agreement (Kendall's W) |
| `test_icc` | Intraclass correlation (rater reliability) |

## Dispatcher Coverage

`run_test()` routes 25 names and aliases to 20 tests; the MCP `run_test` tool
lists 26 names. The Python dispatcher does not route
`test_anova_2way`, `test_theilsen`, `test_cochran_q`,
`test_kendalls_w`, `test_icc`, or `test_normality` by name (call these
directly, e.g. `sst.test_cochran_q(...)`), and the MCP tool does not route
`test_kendalls_w` or `test_icc`.

Two of the MCP names answer in their own form: `theilsen` gives the slope with its
interval and no p-value, `anova_2way` one entry per effect (it needs three arrays:
the values, the level of factor A and that of factor B of each value).

These 6, and `test_anova_rm` and `test_mcnemar` too, answer through `/api/v1/stats` (one operation per
input shape, never an overload of `tests.run`): `factorial-anovas.run`
(`test_anova_2way`), `repeated-measures.run` (`test_anova_rm`,
`test_cochran_q`), `paired-tables.run` (`test_mcnemar`),
`agreements.run` (`test_icc`, `test_kendalls_w`),
`robust-regressions.run` (`test_theilsen`), `normality-checks.run`
(`test_normality`). CLI subcommands carry an `execute-` prefix (`scitex-stats tests
execute-factorial-anovas --body …`) and MCP tools (`stats_factorial_anovas_run`,
…).

## Results of 1.3.0 and earlier

These functions gave wrong numbers up to 1.3.0 and are corrected in 1.4.0. A result that
an older version computed has to be computed again from the data. The changelog of 1.4.0
has the full list; these are the most used:

- `posthoc.posthoc_tukey`, `posthoc.posthoc_games_howell`: `pvalue` and `pstars` were not
  adjusted for multiple comparisons, so some pairs had a star wrongly.
- MCP `run_test("normality")`: always p = 1. `"shapiro"` was right.
- `test_anova_2way`: all three F tests, when the cells have unequal counts.
- `test_anova_rm`: no Greenhouse-Geisser correction with pingouin installed.
- `test_cochran_q`: `effect_size` grew with the number of subjects; Q and p were right.

## Dispatcher Aliases

The `run_test()` dispatcher accepts aliases:

| Alias | Maps to |
|-------|---------|
| `"ttest"` | `test_ttest_ind` |
| `"ttest_ind"` | `test_ttest_ind` |
| `"ttest_paired"` | `test_ttest_rel` |
| `"mann_whitney"` | `test_mannwhitneyu` |
| `"brunnermunzel"` | `test_brunner_munzel` |
