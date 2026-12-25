---
description: |
  [TOPIC] Quick Start
  [DETAILS] run_test, recommend_tests, describe, effect sizes.
tags: [scitex-stats-quick-start, scitex-stats]
---


# Quick Start

## Python API

```python
import scitex_stats as ss

# Run a t-test via unified dispatcher
result = ss.run_test("ttest_ind", group1, group2)
# Returns dict: statistic, p_value, effect_size, effect_size_ci_lower,
#   effect_size_ci_upper, power, n_x, n_y, apa, ...

# Recommend a primary test from the data (design: "independent" or "paired")
rec = ss.recommend_test([group1, group2], design="independent")
rec["primary"]["test_id"], rec["primary"]["reason"]

# Descriptive statistics
values, names = ss.describe(data)

# Individual test functions (26 available)
result = ss.test_ttest_ind(group1, group2)
result = ss.test_anova([group1, group2, group3])
result = ss.test_pearson(x, y)
result = ss.test_chi2(contingency_table)

# p-value to stars
stars = ss.p_to_stars(0.003)  # → "**"
```

## run_test() — Unified Dispatcher

```python
ss.run_test(
    test_name,       # str: test name or alias (e.g., "ttest_ind", "ttest", "anova")
    data=None,       # first sample
    data2=None,      # second sample (two-sample / paired tests)
    groups=None,     # list of samples (anova, kruskal, friedman): groups=[g1, g2, g3]
    alternative="two-sided",  # "two-sided", "less", "greater"
    return_as="dict",         # "dict" or "dataframe"; see below
)
```

Aliases: `"ttest"` → `test_ttest_ind`, `"mann_whitney"` → `test_mannwhitneyu`, etc.

## return_as Formats

`run_test`:
- `"dict"` — Python dict, JSON-safe (default)
- `"dataframe"` — pandas DataFrame
- `"latex"` / `"json"` — the whole result as a LaTeX table / JSON string. The
  t-tests, Brunner-Munzel, Wilcoxon and Friedman ignore these two and return
  the dict.

For an APA line in LaTeX use `result["apa"]["latex"]`. `run_test`,
`recommend_tests` and `describe` also accept `"result"` (a scitex-dev `Result`
object); `recommend_tests` and `describe` accept no other value.

## List Available Tests

```python
ss.available_tests()
# → ['anova', 'brunner_munzel', 'brunnermunzel', 'chi2', 'fisher', 'friedman',
#    'kendall', 'kruskal', 'ks_1samp', 'ks_2samp', 'mann_whitney',
#    'mannwhitneyu', 'pearson', 'shapiro', 'spearman', 'ttest', 'ttest_1samp',
#    'ttest_ind', 'ttest_paired', 'ttest_rel', 'ttest_welch', 'wilcoxon']
```

These are the names `run_test` accepts. The other 8 tests are called directly;
see [22_test-catalog.md](22_test-catalog.md#dispatcher-coverage).
