CLI Reference
=============

SciTeX Stats provides a command-line interface via the ``scitex-stats`` command.

Overview
--------

.. code-block:: bash

   scitex-stats --help-recursive    # Show all public commands and subcommands

Core Commands
-------------

.. code-block:: bash

   scitex-stats list-python-apis         # List all Python API functions
   scitex-stats list-python-apis -v      # With short docstrings
   scitex-stats list-python-apis -vv     # With full docstrings

Run a test on a CSV
-------------------

.. code-block:: bash

   printf 'group_a,group_b\n1,4\n2,8\n3,5\n4,10\n5,11\n' > groups.csv
   scitex-stats tests execute ttest_ind groups.csv --x group_a --y group_b

The command compares the two named columns and writes the result as JSON.
Read the full p-value from ``pvalue`` and the APA report text from
``apa.plain``.

Run the standalone calculator
-----------------------------

With ``scitex-stats[server]`` installed, run the calculator locally:

.. code-block:: bash

   scitex-stats gui serve

Open the URL printed by the command. To verify server-signed project results
across restarts, generate a private random key and supply it as
``SCITEX_STATS_DJANGO_SECRET`` in the environment for every launch. Set it
before calculating and saving results.
Without it, the standalone server uses a fresh signing key at each start.
Saved JSON remains readable after a key change, but the new server cannot
verify the old signatures.

MCP Subcommands
---------------

.. code-block:: bash

   scitex-stats mcp start           # Start MCP server
   scitex-stats mcp doctor          # Check MCP dependencies
   scitex-stats mcp install         # Show installation instructions
   scitex-stats mcp list-tools      # List available MCP tools
   scitex-stats mcp list-tools -v   # With signatures
