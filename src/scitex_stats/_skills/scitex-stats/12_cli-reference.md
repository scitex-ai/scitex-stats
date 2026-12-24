---
description: |
  [TOPIC] Cli Reference
  [DETAILS] run tests, recommend, describe from the terminal.
tags: [scitex-stats-cli-reference, scitex-stats]
---


# CLI Reference

```bash
# Entry point
scitex-stats <command> [options]

# Run a test
scitex-stats tests execute ttest_ind data.csv --x group_a --y group_b
scitex-stats tests execute anova data.csv --groups col1,col2,col3

# Recommend tests
scitex-stats tests recommend --n-groups 2 --sample-sizes 30,28           # from the design
scitex-stats tests recommend-test data.csv --groups group_a,group_b --design independent

# Descriptive statistics
scitex-stats tests describe data.csv -c group_a

# MCP server
scitex-stats mcp start              # stdio transport (Claude Desktop)
scitex-stats mcp start -t sse       # SSE for HTTP clients
scitex-stats mcp doctor             # Diagnose MCP setup
scitex-stats mcp list-tools -vv     # List tools with descriptions

# Skills
scitex-stats skills list
scitex-stats skills get 02_quick-start

# Browse API
scitex-stats list-python-apis -v
```
