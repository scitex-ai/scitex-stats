SciTeX Stats
============

.. image:: _static/scitex-logo-banner.png
   :alt: SciTeX Stats
   :align: center
   :width: 400px

.. raw:: html

   <p align="center"><b>Publication-ready statistical testing with 26 tests, effect sizes, power analysis, and APA formatting</b></p>
   <br>

**SciTeX Stats** helps recommend tests, run analyses, and format results.
Tests run through ``run_test`` share a result dictionary with a statistic,
p-value, and APA text. Effect sizes, confidence intervals, and power depend on
the test. See :doc:`unified_output` for the result fields.

.. toctree::
   :maxdepth: 2
   :caption: Getting Started

   installation
   quickstart

.. toctree::
   :maxdepth: 2
   :caption: User Guide

   choosing_tests
   unified_output
   cli
   mcp

.. toctree::
   :maxdepth: 2
   :caption: API Reference

   api/index

.. toctree::
   :maxdepth: 2
   :caption: Examples

   examples

Quick Example
-------------

.. code-block:: python

   import numpy as np
   import scitex_stats as ss

   rng = np.random.default_rng(42)
   group1 = rng.normal(0, 1, 30)
   group2 = rng.normal(0.5, 1, 30)

   ctx = ss.StatContext(
       n_groups=2, sample_sizes=[len(group1), len(group2)],
       outcome_type="continuous", design="between", paired=False,
   )
   test_id = ss.recommend_tests(ctx, top_k=1)[0]
   result = ss.run_test(test_id, data=group1, data2=group2)
   print(result["apa"]["plain"])

For this design, ``recommend_tests`` returns Welch's t-test first.
See :doc:`choosing_tests` for other designs and assumptions.

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
