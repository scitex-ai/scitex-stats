---
description: |
  [TOPIC] Environment variables
  [DETAILS] CLI skill destinations and completion paths actually read by Stats.
tags: [scitex-stats-env-vars, scitex-stats]
---

# scitex-stats — Environment Variables

| Variable | Purpose | Default |
|---|---|---|
| `SCITEX_STATS_SKILLS_DIR` | Flat base destination for `skills install`; an explicit `--directory` takes precedence. | unset: scitex-dev's `~/.scitex/skills/stats/public/` layout |
| `SCITEX_DIR` | Base path for the completion drop-in under `stats/runtime/completion/`. This does not relocate every Stats runtime path. | `~/.scitex/` |

Importing `scitex_stats` reads no `.env` file and leaves `os.environ`
unchanged (scitex-config#47). The CLI does not currently consume `SCITEX_STATS_CONFIG`,
`./config.yaml` or `~/.scitex/stats/config.yaml` as command defaults.

`_SCITEX_LOGGING_AVAILABLE` is a Python boolean reflecting whether
`scitex_logging` imported successfully; it is not an environment variable.

Standalone GUI variables are documented in [20_env-vars.md](20_env-vars.md).

## Source and behavioral checks

- `_cli/skills_group.py::_env_skills_base` and `skills_install` own
  destination precedence. See `tests/scitex_stats/_cli/test_skills_group.py`
  and `tests/integration/test_skills_install_preservation.py`.
- `_cli/_completion.py` owns the completion path. Its existing controls are in
  `tests/scitex_stats/_cli/test__completion.py`.
- `tests/integration/test_import_no_dotenv_export.py` checks that import has no
  `.env` side effect; `_logging.py` owns logger detection.
  These source references do not establish every dependent package's behavior.
