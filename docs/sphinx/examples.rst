Examples
========

The source checkout includes three runnable Jupyter notebooks under
``examples/``. CI executes each notebook end to end.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Notebook
     - Workflow
   * - `01_basic_ttest.ipynb <https://github.com/scitex-ai/scitex-stats/blob/develop/examples/01_basic_ttest.ipynb>`__
     - ``run_test("ttest_ind", …)`` → unified result dict → APA string
   * - `02_test_recommendation.ipynb <https://github.com/scitex-ai/scitex-stats/blob/develop/examples/02_test_recommendation.ipynb>`__
     - ``StatContext`` → ``recommend_tests`` → top recommendation through ``run_test``
   * - `03_multiple_comparison.ipynb <https://github.com/scitex-ai/scitex-stats/blob/develop/examples/03_multiple_comparison.ipynb>`__
     - Family of comparisons → ``correct.correct_fdr`` (Benjamini-Hochberg)

From the source checkout, use the same Python environment in which you installed
``scitex-stats``. The runner refreshes the notebook outputs in place.

.. code-block:: bash

   python -m pip install nbconvert ipykernel
   bash examples/00_run_all.sh


Example 1 — Basic t-test
-------------------------

.. figure:: _static/example_ttest_figure.png
   :alt: Example t-test visualization
   :align: center
   :width: 60%

   **Figure 1.** Box plot with individual data points, significance bracket,
   p-value, and effect size — generated from the unified result dictionary.

.. code-block:: python

   import numpy as np
   import scitex_stats as ss

   rng = np.random.default_rng(42)
   group1 = rng.normal(0.0, 1.0, 30)
   group2 = rng.normal(0.5, 1.0, 30)

   result = ss.run_test("ttest_ind", data=group1, data2=group2)

   assert result["stat_symbol"] == "t"
   assert result["effect_size_metric"] == "Cohen's d"
   print(result["formatted"])
   # → t = -2.923, p = .005, Cohen's d = -0.755, **


Example 2 — Automatic test recommendation
------------------------------------------

.. code-block:: python

   import scitex_stats as ss

   ctx = ss.StatContext(
       n_groups=2,
       sample_sizes=[30, 30],
       outcome_type="continuous",
       design="between",
       paired=False,
   )
   print(ss.recommend_tests(ctx, top_k=3))
   # → ['ttest_welch', 'brunner_munzel', 'mannwhitneyu']


Example 3 — Multiple comparison correction
-------------------------------------------

.. code-block:: python

   from scitex_stats import correct

   results = [
       {"pvalue": 0.010, "var_x": "A", "var_y": "B"},
       {"pvalue": 0.040, "var_x": "A", "var_y": "C"},
       {"pvalue": 0.030, "var_x": "A", "var_y": "D"},
       {"pvalue": 0.200, "var_x": "B", "var_y": "C"},
       {"pvalue": 0.005, "var_x": "B", "var_y": "D"},
       {"pvalue": 0.080, "var_x": "C", "var_y": "D"},
   ]

   corrected = correct.correct_fdr(results, alpha=0.05, method="bh")
   # → BH-adjusted p-values + rejection mask + α_adjusted per comparison
