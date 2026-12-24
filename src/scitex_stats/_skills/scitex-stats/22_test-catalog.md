---
description: |
  [TOPIC] Test Catalog
  [DETAILS] parametric, nonparametric, correlation, categorical, normality, agreement.
tags: [scitex-stats-test-catalog, scitex-stats]
---


# Test Catalog (25 Tests)

## Parametric (6)

| Function | Use Case |
|----------|----------|
| `test_ttest_ind` | Independent two-sample t-test |
| `test_ttest_rel` | Paired/related samples t-test |
| `test_ttest_1samp` | One-sample t-test vs. population mean |
| `test_anova` | One-way ANOVA (3+ groups) |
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

`run_test()` routes 22 names and aliases to 17 tests; the MCP `run_test` tool
lists 23 names. The Python dispatcher does not route `test_anova_rm`,
`test_anova_2way`, `test_theilsen`, `test_mcnemar`, `test_cochran_q`,
`test_kendalls_w`, `test_icc`, or `test_normality` by name (call these
directly, e.g. `sst.test_mcnemar(...)`), and the MCP tool does not route
`test_kendalls_w` or `test_icc`.

Three of the 23 MCP names do not work through MCP `run_test`: `theilsen` and
`anova_2way` always return `success: false`, and `normality` always returns
`p_value: 1.0`, whatever the data. Use the direct operations below, or
`shapiro` for normality.

The 8 direct-call tests answer through `/api/v1/stats` (one operation per
input shape, never an overload of `tests.run`): `factorial-anovas.run`
(`test_anova_2way`), `repeated-measures.run` (`test_anova_rm`,
`test_cochran_q`), `paired-tables.run` (`test_mcnemar`),
`agreements.run` (`test_icc`, `test_kendalls_w`),
`robust-regressions.run` (`test_theilsen`), `normality-checks.run`
(`test_normality`). CLI subcommands carry an `execute-` prefix (`scitex-stats tests
execute-factorial-anovas --body …`) and MCP tools (`stats_factorial_anovas_run`,
…).

## Known limits

Do not report these values; compute them as stated instead.

- `test_anova_rm`: with pingouin installed (a base dependency) the sphericity
  step fails with a `UserWarning` and no Greenhouse-Geisser correction is
  applied, even with `correction="gg"`. For 3+ conditions use
  `pingouin.rm_anova(..., correction=True)`.
- `test_anova_2way`: valid for balanced designs (equal cell counts) only.
  With unequal counts all three F tests can be wrong, the interaction included;
  use `statsmodels` `anova_lm(..., typ=2)`.
- `test_cochran_q`: Q and p are right; `effect_size` is not (it grows with the
  number of subjects). Use Kendall's W = Q / (n (k − 1)).
- `posthoc.posthoc_tukey` / `posthoc.posthoc_games_howell`: `pvalue` and
  `pstars` are not adjusted for multiple comparisons. Use
  `sst.posthoc_test(groups, method="tukey")` (`p_adj`) or `sst.run_posthoc(groups)`.

## Dispatcher Aliases

The `run_test()` dispatcher accepts aliases:

| Alias | Maps to |
|-------|---------|
| `"ttest"` | `test_ttest_ind` |
| `"ttest_ind"` | `test_ttest_ind` |
| `"ttest_paired"` | `test_ttest_rel` |
| `"mann_whitney"` | `test_mannwhitneyu` |
| `"brunnermunzel"` | `test_brunner_munzel` |
