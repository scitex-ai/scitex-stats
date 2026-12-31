Unified Output Format
=====================

Tests run through ``run_test`` return a **result dictionary** with shared
fields. Use ``result["apa"]["plain"]`` for the report line. Use
``result["formatted"]`` for a compact summary. The available effect sizes,
confidence intervals, and power depend on the test.

Result Dictionary
-----------------

.. code-block:: json

   {
     "test_method": "Student's t-test (independent)",
     "statistic": -2.923,
     "stat_symbol": "t",
     "alternative": "two-sided",
     "n_x": 30,
     "n_y": 30,
     "pvalue": 0.0049,
     "stars": "**",
     "alpha": 0.05,
     "significant": true,
     "effect_size": -0.755,
     "effect_size_metric": "Cohen's d",
     "effect_size_interpretation": "medium",
     "power": 0.820,
     "H0": "μ(x) = μ(y)",
     "formatted": "t = -2.923, p = .005, Cohen's d = -0.755, **",
     "apa": {
       "plain": "t(58) = −2.92, p = .005, d = −0.75, 95% CI [−1.28, −0.23], n₁ = 30, n₂ = 30"
     }
   }

Key Fields
----------

.. list-table:: **Table 1.** Result keys for tests run through the dispatcher. Effect size and power fields appear where supported.
   :header-rows: 1
   :widths: 25 15 60

   * - Key
     - Type
     - Description
   * - ``test_method``
     - str
     - Human-readable test name
   * - ``statistic``
     - float
     - Test statistic value
   * - ``stat_symbol``
     - str
     - Symbol for the statistic (t, F, U, W, χ², r, ρ)
   * - ``pvalue``
     - float
     - p-value
   * - ``stars``
     - str
     - Significance stars: ``***`` (p<0.001), ``**`` (p<0.01), ``*`` (p<0.05), ``ns``
   * - ``alpha``
     - float
     - Significance level (default 0.05)
   * - ``significant``
     - bool
     - Whether to reject H0
   * - ``effect_size``
     - float
     - Effect size value
   * - ``effect_size_metric``
     - str
     - Which metric (Cohen's d, eta², Cramér's V, r, ρ, etc.)
   * - ``effect_size_interpretation``
     - str
     - Magnitude: negligible, small, medium, or large
   * - ``power``
     - float
     - Statistical power (when calculable)
   * - ``H0``
     - str
     - Null hypothesis in plain text
   * - ``formatted``
     - str
     - Compact formatted summary
   * - ``apa``
     - dict
     - APA output in several formats, including ``plain`` text

Null Hypotheses
---------------

Every test now includes ``H0``, the null hypothesis in plain language:

.. list-table:: **Table 2.** Null hypotheses for all test families.
   :header-rows: 1
   :widths: 30 70

   * - Test
     - H0
   * - t-test (independent)
     - μ(x) = μ(y)
   * - t-test (paired)
     - μ(before - after) = 0
   * - t-test (1-sample)
     - μ(sample) = 0
   * - Mann-Whitney U
     - x and y follow the same distribution
   * - Wilcoxon signed-rank
     - The distribution of before - after is symmetric about zero (two-sided)
   * - Brunner-Munzel
     - P(x > y) + ½ P(x = y) = 0.5 for a two-sided test
   * - ANOVA
     - All groups have equal population means
   * - Kruskal-Wallis
     - All groups follow the same distribution
   * - Friedman
     - All conditions have the same distribution
   * - Pearson
     - No linear correlation between x and y
   * - Spearman
     - No monotonic correlation between x and y
   * - Kendall
     - No monotonic association between x and y
   * - Shapiro-Wilk
     - Data are normally distributed
   * - Chi-squared
     - Two variables are independent
   * - Fisher's exact
     - Two variables are independent (OR = 1)
   * - McNemar
     - Marginal proportions are equal (no change)

For Mann-Whitney U and Kruskal-Wallis, interpreting a rank difference as a
median difference requires distributions that differ only by a location shift.

Significance Stars
------------------

The ``stars`` field follows the standard convention:

.. list-table::
   :header-rows: 1
   :widths: 20 30 50

   * - Stars
     - p-value range
     - Interpretation
   * - ``***``
     - p < 0.001
     - Highly significant
   * - ``**``
     - p < 0.01
     - Very significant
   * - ``*``
     - p < 0.05
     - Significant
   * - ``ns``
     - p >= 0.05
     - Not significant

Working with Results
--------------------

.. code-block:: python

   import scitex_stats as ss

   group1 = [1, 2, 3, 4, 5]
   group2 = [4, 8, 5, 10, 11]
   result = ss.run_test("ttest_ind", data=group1, data2=group2)

   # Quick report
   print(result["apa"]["plain"])

   # Programmatic access
   if result["significant"]:
       print(f"Reject H0: {result['H0']}")
       print(f"Effect: {result['effect_size_interpretation']}")

   # Convert to significance stars
   stars = ss.p_to_stars(0.003)  # "**"

Significance stars use a strict "less than", the same rule as
"p < .05 is significant": p < .001 gives ``***``, p < .01 gives ``**``,
p < .05 gives ``*``, otherwise ``ns``. A p-value exactly on a threshold
falls in the weaker band: ``p_to_stars(0.05) == "ns"``,
``p_to_stars(0.01) == "*"``, ``p_to_stars(0.001) == "**"``. The
``significant`` flag is ``p < alpha`` on the same rule.

Displayed p-values follow APA 7: three decimals without a leading zero
(``p = .012``, ``p < .001``). For journals that want ``0.012``, the
formatter ``scitex_stats._utils._apa.format_p`` (and ``format_p_text``)
takes ``leading_zero=True``. The stored ``pvalue`` is never rounded.
