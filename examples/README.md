# Choosing a statistical test

The [Bike Sharing example](bike-sharing/) compares working days and days off
over the whole day, then adjusts the 24 hourly comparisons together.

This flowchart shows candidate tests by outcome and study design. Check the
assumptions of the candidate and match its hypothesis to your research question.
Brunner–Munzel compares relative ranks of independent groups. Welch's t-test
compares means and allows unequal variances.

For a one-sample Wilcoxon signed-rank test, pass your sample and an equally
sized array filled with the null value as the second sample. The signed-rank
test assumes symmetric paired differences under the null.

The [test recommendation notebook](02_test_recommendation.ipynb) shows how
to turn a study design into candidate tests and run the top recommendation.

```mermaid
flowchart TB
    Start([Choose a test]) --> Outcome{Outcome type?}

    Outcome -->|Continuous| K{# groups?}
    Outcome -->|Ordinal / ranked| K
    Outcome -->|Categorical / counts| Cat{Design?}
    Outcome -->|Correlation| Corr{Variable types?}

    K -->|1| OneSamp{Normal?}
    OneSamp -->|Yes| OS1[t-test 1-sample]
    OneSamp -->|Symmetric differences| OS2[Wilcoxon vs. null value]

    K -->|2| Two{Paired?}
    Two -->|No| TwoInd{Approximately normal?}
    Two -->|Yes| TwoP{Normal diffs?}
    TwoInd -->|Yes| TI1[Welch or pooled t-test]
    TwoInd -->|Compare ranks| TI2[Brunner-Munzel]
    TwoP -->|Yes| TP1[t-test paired]
    TwoP -->|Symmetric differences| TP2[Wilcoxon signed-rank]

    K -->|3+| Many{Design?}
    Many -->|Between| MB{Outcome and variances?}
    Many -->|Within| MW{Normal?}
    Many -->|2-factor| M2[ANOVA 2-way]
    MB -->|Normal, equal variance| MB1[ANOVA 1-way]
    MB -->|Normal, unequal variance| MB3[Welch ANOVA]
    MB -->|Compare ranks| MB2[Kruskal-Wallis]
    MW -->|Yes| MW1[ANOVA repeated-measures]
    MW -->|No| MW2[Friedman]

    Cat -->|"2×2 unpaired"| Cat1[Fisher exact]
    Cat -->|"larger contingency"| Cat2[Chi-squared]
    Cat -->|"2×2 paired"| Cat3[McNemar]
    Cat -->|"3+ repeated binary"| Cat4["Cochran's Q"]

    Corr -->|Continuous + linear| Co1[Pearson]
    Corr -->|Monotonic / ranks| Co2[Spearman]
    Corr -->|Small n, ties| Co3[Kendall τ]
    Corr -->|With outliers| Co4[Theil-Sen]

    style TI2 fill:#27ae60,stroke:#2c3e50,color:#fff
    style Start fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<sub><b>Figure 1.</b> Candidate tests by outcome and study design.</sub>
