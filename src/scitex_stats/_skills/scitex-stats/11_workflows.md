---
description: |
  [TOPIC] Workflows
  [DETAILS] group comparisons, correlations, normality, post-hoc, power.
tags: [scitex-stats-workflows, scitex-stats]
---


# Common Workflows

## "Compare two groups"

```python
import scitex_stats as ss

# Recommend the primary test before looking at any p-value
rec = ss.recommend_test([group1, group2], design="independent")
# Uses normality check, variances and the stated design; see rec["primary"]

# Then run it
result = ss.run_test(rec["primary"]["test_id"], group1, group2)
# result = {statistic, p_value, effect_size, apa, formatted, n_x, n_y, ...}
# t-tests add effect_size_ci_lower / effect_size_ci_upper and power
```

## "Compare multiple groups"

For independent groups with potentially unequal variances, pair Welch ANOVA
with Games–Howell.

```python
groups = [group1, group2, group3]
result = ss.test_welch_anova(groups)
# By default, a defined, nonsignificant Welch ANOVA p-value skips Games–Howell.
posthoc = ss.run_posthoc(groups, omnibus="welch_anova", omnibus_pvalue=result["pvalue"])
adjusted_pvalues = [row["pvalue_adjusted"] for row in posthoc["comparisons"]]
```

When equal variances are assumed in advance, use `ss.test_anova(groups)` and
`ss.run_posthoc(groups, equal_variances=True, omnibus_pvalue=result["pvalue"])`
for Tukey's HSD. Set `result` to the result of that ANOVA.
To run a specific comparison method directly, use
`ss.posthoc_test(groups, method="tukey")`. It uses the same
`comparisons` and `pvalue_adjusted` fields.

## "Check correlation"

```python
result = ss.test_pearson(x, y)    # parametric
result = ss.test_spearman(x, y)   # nonparametric
result = ss.test_kendall(x, y)    # ordinal
```

## "Correct for multiple comparisons"

```python
p_values = [0.01, 0.04, 0.03, 0.08]
corrected = ss.correct_pvalues(p_values, method="fdr_bh")      # Benjamini-Hochberg
corrected = ss.correct_pvalues(p_values, method="bonferroni")  # Bonferroni
corrected = ss.correct_pvalues(p_values, method="holm")        # Holm-Bonferroni
corrected["corrected_pvalues"], corrected["reject_null"]
```

## "Check normality before choosing test"

```python
result = ss.test_shapiro(data)
result = ss.test_normality(data)   # combined normality check
# Kolmogorov-Smirnov compares with N(0, 1) by default. For another mean / SD
# pass values fixed in advance; estimated from `data` they make p too large.
result = ss.test_ks_1samp(data, args=(mean, sd))
```

## "Calculate power / sample size"

```python
from scitex_stats.power import power_analysis

result = power_analysis(
    test_type="ttest",     # or "anova", "correlation", "chi2"
    effect_size=0.5,    # Cohen's d
    alpha=0.05,
    power=0.8,
)
# result["required_n1"], result["required_n2"] → 64, 64
```

## "Format results for publication"

```python
result = ss.run_test("ttest_ind", g1, g2)
result["apa"]["plain"]
# → "t(58) = −2.92, p = .005, d = −0.75, 95% CI [−1.28, −0.23], n₁ = 30, n₂ = 30"
result["apa"]["latex"]   # the same line in LaTeX
```
