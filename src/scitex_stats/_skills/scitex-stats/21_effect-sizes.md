---
description: |
  [TOPIC] Effect Sizes
  [DETAILS] Cohen's d, Cliff's delta, eta squared, epsilon squared, probability of superiority.
tags: [scitex-stats-effect-sizes, scitex-stats]
---


# Effect Sizes

The `effect_sizes` submodule provides measures of practical significance.

## Available Measures

| Measure | Function in `effect_sizes` | Use Case |
|---------|--------|----------|
| Cohen's d | `cohens_d(x, y)` | Standardized mean difference (parametric) |
| Cliff's delta | `cliffs_delta(x, y)` | Non-overlapping proportion (nonparametric) |
| Eta squared | `eta_squared([g1, g2, g3])` | ANOVA effect size |
| Rank eta squared based on H | `epsilon_squared([g1, g2, g3])` (historical name) | Kruskal-Wallis effect size |
| Probability of superiority | `prob_superiority(x, y)` | P(X > Y) + P(X = Y) / 2 for two groups |

## Usage

```python
from scitex_stats import effect_sizes

# Cohen's d for two groups
d = effect_sizes.cohens_d(group1, group2)

# Cliff's delta (nonparametric alternative)
delta = effect_sizes.cliffs_delta(group1, group2)
```

## Interpretation Thresholds

| Measure | Small | Medium | Large |
|---------|-------|--------|-------|
| Cohen's d | 0.2 | 0.5 | 0.8 |
| Cliff's delta | 0.15 | 0.33 | 0.47 |
| Eta squared | 0.01 | 0.06 | 0.14 |
| Rank eta squared | 0.01 | 0.06 | 0.14 |

## Automatic Effect Size in run_test

When using `run_test()`, effect sizes are automatically computed and included in the result dict under the `effect_size` key.
