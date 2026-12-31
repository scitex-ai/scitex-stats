---
description: |
  [TOPIC] CLI Reference
  [DETAILS] tests / mcp / python-api / skills / gui / completion groups and the top-level commands.
tags: [scitex-stats-cli-reference, scitex-stats]
---


# CLI Reference

```bash
scitex-stats --help
scitex-stats --help-recursive   # full tree (root + every subcommand)
scitex-stats --version
```

Top-level groups: `tests`, `mcp`, `python-api`, `skills`, `gui`, `completion`.
Top-level leaves: `generate-report`, `verify`, `validate-apa`,
`list-python-apis`, `format-pvalue`.

## tests — run / describe / recommend statistical tests

```bash
scitex-stats tests list                            # all 25 test names (aliases included)
scitex-stats tests execute ttest_ind data.csv \
    --x group_a --y group_b
scitex-stats tests execute anova data.csv --groups col1,col2,col3
scitex-stats tests execute pearson data.csv --x x --y y
scitex-stats tests describe data.csv -c group_a
scitex-stats tests recommend --n-groups 2 --sample-sizes 30,28   # from the design only

# From the data: every column is one group unless --groups names them
scitex-stats tests recommend-test data.csv --groups group_a,group_b --design independent
scitex-stats tests check-applicability data.csv --groups group_a,group_b --design independent
scitex-stats tests execute-all data.csv --groups group_a,group_b --design independent
```

`--alternative {two-sided,greater,less}` and `--popmean FLOAT` available
where the underlying test supports them. All commands accept
`--json/--no-json` (default JSON).

Eight tests (factor designs, repeated measures, paired tables,
rating matrices, regressor pairs, sample lists) run through JSON-body
subcommands — one per input shape, mirroring `/api/v1/stats`:

```bash
scitex-stats tests execute-factorial-anovas --body '{"values": [...], "factor_a": [...], "factor_b": [...]}'
scitex-stats tests execute-repeated-measures --body '{"matrix": [[...]], "test": "anova_rm"}'
scitex-stats tests execute-paired-tables --body '{"table": [[59, 6], [16, 19]]}'
scitex-stats tests execute-agreements --body '{"ratings": [[...]], "test": "icc"}'
scitex-stats tests execute-robust-regressions --body '{"x": [...], "y": [...]}'
scitex-stats tests execute-normality-checks --body '{"samples": [[...], [...]]}'
```

Each takes exactly one of `--body JSON` / `--body-file PATH` (`-` = stdin).

## generate-report — one bundled report

```bash
# One column per group. Writes PDF, HTML and Markdown; PDF needs scitex-stats[report]
scitex-stats generate-report data.csv --out report.pdf
scitex-stats generate-report data.csv --out report.html --format html,md   # without PDF
```

## mcp — MCP server commands

```bash
scitex-stats mcp list-tools           # enumerate registered MCP tools (-vv: descriptions)
scitex-stats mcp doctor               # verify deps + tool count + CLI
scitex-stats mcp install              # Claude Desktop config snippet
scitex-stats mcp start                # stdio (default) — long-running
scitex-stats mcp start -t sse         # SSE for HTTP clients
scitex-stats mcp start --dry-run      # preview launch plan
```

MCP support is included in the base install. `start` is mutating (long-running server) — use
`-y/--yes` to skip the confirmation prompt in scripts.

## python-api / list-python-apis — package introspection

```bash
scitex-stats python-api list scitex_stats
scitex-stats python-api list scitex_stats.correct --json
scitex-stats list-python-apis -v --max-depth 3
```

`list-python-apis` is a convenience alias for
`python-api list scitex_stats`.
Discovery descends into the requested module's namespace. Explicitly exported
third-party callables and modules remain listed, but dependency module internals
are not recursively enumerated. Request a dependency directly to inspect its API.


## skills — bundled agent-facing skills

```bash
scitex-stats skills list
scitex-stats skills get 02_quick-start
scitex-stats skills install                  # → ~/.scitex/skills/stats/public/
scitex-stats skills install --directory /path/to/agent/skills
scitex-stats skills install --no-link --directory /path/to/agent/skills
scitex-stats skills install --dry-run
```

## format-pvalue — p-value to significance stars

```bash
scitex-stats format-pvalue 0.001    # → **   (*** needs p < .001)
scitex-stats format-pvalue 0.5      # → ns
```

## Configuration

Commands use their explicit arguments and built-in defaults. A package-wide
YAML configuration loader is not currently wired into the CLI:
`./config.yaml`, `SCITEX_STATS_CONFIG` and
`~/.scitex/stats/config.yaml` do not supply command defaults.

For skills installation, `--directory` takes precedence over
`SCITEX_STATS_SKILLS_DIR`; otherwise scitex-dev installs into its layout
`~/.scitex/skills/stats/public/scitex-stats/` and links each skill into
`~/.agents/skills/` (read by Codex) and `~/.claude/skills/`. The shared installer protects
caller-owned files. With a flat destination, the optional `--claude-symlink`
compatibility flag remains available.

See [14_env-vars.md](14_env-vars.md) for the env vars `scitex-stats`
reads at runtime.
