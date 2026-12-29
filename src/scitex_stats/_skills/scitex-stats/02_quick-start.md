---
description: |
  [TOPIC] Quick Start
  [DETAILS] smallest end-to-end ttest_ind example with effect size + power.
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
([more formats](10_quick-start.md#return_as-formats)). Its result has the
p-value under both `pvalue` and `p_value`.

## Auto-recommend a test for your design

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

## Same workflow from the CLI

```bash
scitex-stats tests execute ttest_ind data.csv --x group_a --y group_b
scitex-stats tests recommend --n-groups 2 --sample-sizes 30,30
```

See [03_python-api.md](03_python-api.md) for the full Python surface and
[04_cli-reference.md](04_cli-reference.md) for the full CLI surface.
