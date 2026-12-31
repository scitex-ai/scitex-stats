#!/usr/bin/env python3
# File: src/scitex_stats/_cli/_integrations.py
"""scitex-dev integrations wired onto the root Click group.

Split out of ``_cli/__init__.py`` to keep that module under the repo's
512-line file-size limit. scitex-dev is a hard dependency (see
pyproject.toml), so a name that is missing there is an error, not a reason
to leave a command out.
"""

from __future__ import annotations

from dataclasses import replace

from scitex_dev.cli import docs_click_group

from ._completion import register_completion_commands


def attach_scitex_dev_integrations(main) -> None:
    """Attach the shell-completion leaves and the ``docs`` group.

    Called once, at import time, from ``_cli/__init__.py`` after ``main``
    and all of its own subcommands/groups are fully defined.
    """
    # Fleet standard completion drop-in v1: `completion install` writes the
    # click-generated script to $SCITEX_DIR/stats/runtime/completion/
    # scitex-stats atomically (never touches ~/.bashrc / ~/.zshrc).
    # Owns the `completion` name, so scitex-dev's rc-appending variant must
    # NOT be attached (it would collide on that name and reintroduce the
    # rc-edit path this contract deletes).
    register_completion_commands(main)

    # `docs list` / `docs get`. The skills group is owned locally
    # (skills_group.py).
    docs = docs_click_group(package="scitex-stats")
    get = docs.commands["get"]
    get.help = "Show documentation. Without PAGE_NAME, list available pages."
    # Newer scitex-dev renders examples from its help spec instead of Click's epilog.
    if hasattr(docs, "_help_spec"):
        from scitex_dev.ecosystem import Example

        docs._help_spec = replace(
            docs._help_spec,
            examples=(
                Example("{prog} docs list"),
                Example("{prog} docs get api/index"),
            ),
        )
        get._help_spec = replace(
            get._help_spec,
            summary=get.help,
            examples=(
                Example("{prog} docs get"),
                Example("{prog} docs get api/index --format html"),
            ),
        )
    else:
        docs.epilog = "\b\n  $ scitex-stats docs get api/index"
        get.epilog = "\b\n  $ scitex-stats docs get api/index --format html"
    main.add_command(docs)


# EOF
