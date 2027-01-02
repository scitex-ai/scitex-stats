MCP Server
==========

SciTeX Stats provides a `Model Context Protocol <https://modelcontextprotocol.io/>`_ (MCP)
server, enabling AI agents to run statistical tests and format publication-ready results
autonomously.

Installation
------------

.. code-block:: bash

   pip install scitex-stats

Starting the Server
-------------------

.. code-block:: bash

   scitex-stats mcp start

MCP Client Configuration
-------------------------

Add to your MCP client configuration (e.g., Claude Desktop, Cursor):

.. code-block:: json

   {
     "mcpServers": {
       "scitex-stats": {
         "command": "scitex-stats",
         "args": ["mcp", "start"]
       }
     }
   }

Available Tools
---------------

.. list-table:: **Table 1.** Main MCP tools for AI-assisted statistical analysis. Run ``scitex-stats mcp list-tools`` for the complete list in your installation.
   :header-rows: 1
   :widths: 25 75

   * - Tool
     - Description
   * - ``recommend_tests``
     - Recommend tests for a stated design (group count, sizes, outcome); ``recommend_test`` works on the data
   * - ``run_test``
     - Execute a statistical test on provided data
   * - ``format_results``
     - Format a result as one line in APA style
   * - ``power_analysis``
     - Calculate statistical power or required sample size
   * - ``correct_pvalues``
     - Apply multiple comparison correction (FDR, Bonferroni, etc.)
   * - ``describe_data``
     - Calculate descriptive statistics
   * - ``bootstrap_ci``
     - Compute a seeded bootstrap confidence interval for a mean or median
   * - ``effect_size``
     - Calculate effect size between groups
   * - ``normality_test``
     - Test whether data follows normal distribution
   * - ``posthoc_test``
     - Run post-hoc pairwise comparisons
   * - ``p_to_stars``
     - Convert p-value to significance stars

Missing values
--------------

Use JSON ``null`` for missing entries in the following MCP tool calls.
Each example shows the tool name and arguments to pass to ``tools/call``.

``describe_data`` omits missing observations. This call reports two
observations with a mean of 2. An empty or all-missing sample returns an
error.

.. code-block:: json

   {
     "name": "describe_data",
     "arguments": {"data": [1, null, 3]}
   }

``bootstrap_ci`` rejects missing observations by default. Set
``nan_policy`` to ``"omit"`` to drop them. This call estimates the median
as 3 and reports ``n_nan_omitted`` as 1.

.. code-block:: json

   {
     "name": "bootstrap_ci",
     "arguments": {
       "data": [1, null, 3, 7],
       "statistic": "median",
       "seed": 7,
       "nan_policy": "omit"
     }
   }

``correct_pvalues`` excludes missing values from the correction and
returns them as ``null`` at their original positions. This call reports
``n_tests`` as 2 and ``corrected_pvalues`` as ``[0.02, null, 0.06]``.

.. code-block:: json

   {
     "name": "correct_pvalues",
     "arguments": {"pvalues": [0.01, null, 0.03], "method": "bonferroni"}
   }

Diagnostics
-----------

.. code-block:: bash

   scitex-stats mcp doctor          # Check dependencies and server health
   scitex-stats mcp list-tools -vv  # List tools with descriptions
