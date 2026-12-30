---
description: |
  [TOPIC] Quick Start
  [DETAILS] smallest end-to-end ttest_ind example with effect size + power; run_test, return_as, recommend_test, describe.
tags: [scitex-stats-quick-start, scitex-stats]
---


# Quick Start

## Smallest end-to-end example — independent two-sample t-test

```python
import numpy as np
import scitex_stats as sst

rng = np.random.default_rng(0)
group_a = rng.normal(loc=0.0, scale=1.0, size=30)
group_b = rng.normal(loc=0.5, scale=1.0, size=30)

result = sst.test_ttest_ind(group_a, group_b)
print(result)
# {'statistic': -3.905, 'pvalue': 0.000248, 'effect_size': -1.008,
#  'effect_size_ci_lower': -1.546, 'effect_size_ci_upper': -0.471,
#  'power': 0.970, 'n_x': 30, 'n_y': 30, ...}   (rounded here)
```

## Same call via the unified dispatcher

```python
result = sst.run_test("ttest_ind", group_a, group_b)
```

`run_test` accepts the same kwargs as the underlying `test_*` function and
also supports `return_as="dict"` or `"dataframe"`
([more formats](#return_as-formats)). Its result has the
p-value under both `pvalue` and `p_value`.

```python
sst.run_test(
    test_name,       # name or alias: "ttest_ind", "ttest", "anova"
    data=None,       # first sample, or the table of chi2, fisher, mcnemar
    data2=None,      # second sample (two-sample / paired tests)
    groups=None,     # list of samples (anova, anova_rm, kruskal, friedman): groups=[g1, g2, g3]
    alternative="two-sided",  # "two-sided", "less", "greater"
    return_as="dict",         # "dict" or "dataframe"; see below
)

sst.available_tests()   # the 25 names and aliases it accepts, for 20 of the 26 tests
```

The other 6 tests are called directly, e.g. `sst.test_icc(...)`; see
[22_test-catalog.md](22_test-catalog.md#dispatcher-coverage).

## return_as formats

- `"dict"`: Python dict, JSON-safe (default)
- `"dataframe"`: pandas DataFrame
- `"latex"` / `"json"`: the whole result as a LaTeX table / JSON string. The
  t-tests, Brunner-Munzel, Wilcoxon and Friedman ignore these two and return
  the dict.

For an APA line in LaTeX use `result["apa"]["latex"]`. `run_test`,
`recommend_tests` and `describe` also accept `"result"` (a scitex-dev `Result`
object); `recommend_tests` and `describe` accept no other value.

## Recommend a test

From the data (design: `"independent"` or `"paired"`):

```python
rec = sst.recommend_test([group_a, group_b], design="independent")
rec["primary"]["test_id"], rec["primary"]["reason"]
```

From the design alone:

```python
ctx = sst.StatContext(
    n_groups=2,
    sample_sizes=[30, 30],
    outcome_type="continuous",
    design="between",
)
sst.recommend_tests(ctx, top_k=3)
# → ['ttest_welch', 'brunner_munzel', 'mannwhitneyu']
```

## Descriptive statistics and stars

```python
values, names = sst.describe(group_a)
sst.p_to_stars(0.003)  # → "**"
```

## Same workflow from the CLI

```bash
scitex-stats tests execute ttest_ind data.csv --x group_a --y group_b
scitex-stats tests recommend --n-groups 2 --sample-sizes 30,30
```

See [03_python-api.md](03_python-api.md) for the full Python surface and
[04_cli-reference.md](04_cli-reference.md) for the full CLI surface.
