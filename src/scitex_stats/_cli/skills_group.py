"""`scitex-stats skills` — list / get / install agent-facing skills bundled with this package.

List/get read the package-owned skill tree. Installation delegates to
scitex-dev: by default its one-root layout install
(`~/.scitex/skills/stats/public/`), or its managed projection into an explicit
directory, so caller-owned files are preserved.
"""

from __future__ import annotations

import os as _os
from pathlib import Path

import click

PKG = "scitex-stats"


def _skills_root() -> Path:
    """Resolve the bundled `_skills/scitex-stats/` directory."""
    import scitex_stats

    pkg_dir = Path(scitex_stats.__file__).parent
    return pkg_dir / "_skills" / PKG


def _list_skill_files(root: Path) -> list[Path]:
    """All `.md` files under `_skills/scitex-stats/` (recursive)."""
    if not root.is_dir():
        return []
    return sorted(p for p in root.rglob("*.md") if p.is_file())


@click.group(name="skills")
def skills_group() -> None:
    """Agent-facing skills bundled with scitex-stats.

    \b
    Examples:
      $ scitex-stats skills list
      $ scitex-stats skills get 01_installation
      $ scitex-stats skills install                      # → ~/.scitex/skills/stats/public/scitex-stats/
      $ scitex-stats skills install --directory /path/to/agent/skills
    """


@skills_group.command(name="list")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable JSON.")
def skills_list(as_json: bool) -> None:
    """List skill files bundled with this package.

    \b
    Example:
      $ scitex-stats skills list
      $ scitex-stats skills list --json
    """
    root = _skills_root()
    files = _list_skill_files(root)
    if as_json:
        import json as _json

        click.echo(
            _json.dumps(
                [{"name": p.stem, "path": str(p)} for p in files],
                indent=2,
            )
        )
        return
    if not files:
        click.echo(f"no skills found at {root}", err=True)
        raise SystemExit(1)
    for p in files:
        rel = p.relative_to(root)
        click.echo(f"{p.stem:36s}  {rel}")


@skills_group.command(name="get")
@click.argument("name")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable JSON.")
def skills_get(name: str, as_json: bool) -> None:
    """Print the contents of a skill file by NAME (e.g. `01_installation`).

    \b
    Example:
      $ scitex-stats skills get 01_installation
      $ scitex-stats skills get 02_quick-start --json
    """
    root = _skills_root()
    target_stem = name[:-3] if name.endswith(".md") else name
    match = next((p for p in _list_skill_files(root) if p.stem == target_stem), None)
    if match is None:
        click.echo(f"skill not found: {name}", err=True)
        available = ", ".join(p.stem for p in _list_skill_files(root)[:8])
        click.echo(f"available: {available}…", err=True)
        raise SystemExit(1)
    if as_json:
        import json as _json

        click.echo(
            _json.dumps(
                {
                    "name": match.stem,
                    "path": str(match),
                    "content": match.read_text(encoding="utf-8"),
                },
                indent=2,
            )
        )
        return
    click.echo(match.read_text(encoding="utf-8"))


def _env_skills_base() -> Path | None:
    """Caller-owned ``SCITEX_STATS_SKILLS_DIR`` (PS-145 plugin-port), or None."""
    override = _os.environ.get("SCITEX_STATS_SKILLS_DIR", "").strip()
    return Path(override).expanduser() if override else None


def _layout_installer():
    """scitex-dev's layout installer, or None when scitex-dev predates it."""
    try:
        from scitex_dev.cli import install_package_skills
    except ImportError:
        return None
    return install_package_skills


def _legacy_skills_base() -> Path:
    """Pre-layout store, used only when scitex-dev has no layout installer."""
    return Path.home() / ".scitex" / "dev" / "skills"


@skills_group.command(name="install")
@click.option(
    "--directory",
    "--dest",
    "dest",
    type=click.Path(),
    default=None,
    help="Flat destination dir (default: $SCITEX_STATS_SKILLS_DIR, else the "
    "~/.scitex/skills/stats/public/ layout).",
)
@click.option(
    "--no-link",
    "no_link",
    is_flag=True,
    help="Copy files instead of symlinking. Default is symlink.",
)
@click.option(
    "--claude-symlink",
    is_flag=True,
    help="With a flat destination: also expose it at ~/.claude/skills/scitex/. "
    "The default layout install links each skill into ~/.claude/skills/.",
)
@click.option("--dry-run", is_flag=True, help="Preview without copying/linking.")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt.")
def skills_install(
    dest: str | None,
    no_link: bool,
    claude_symlink: bool,
    dry_run: bool,
    yes: bool,
) -> None:
    """Install this package's skills.

    \b
    Destination (precedence order):
      1. --directory <path>
      2. $SCITEX_STATS_SKILLS_DIR
      3. scitex-dev's layout: ~/.scitex/skills/stats/public/scitex-stats/,
         each skill linked into ~/.agents/skills/ (read by Codex) and
         ~/.claude/skills/
      4. ~/.scitex/dev/skills/ (deprecated; only with a scitex-dev older
         than 0.70)

    A flat destination (1, 2, 4) gets scitex-dev's managed projection
    (symlinked by default). With it, --claude-symlink also exposes the
    destination at ~/.claude/skills/scitex/.

    \b
    Example:
      $ scitex-stats skills install
      $ scitex-stats skills install --dry-run
      $ scitex-stats skills install --directory /path/to/agent/skills
      $ scitex-stats skills install --no-link --directory /tmp/scitex-stats-skills
    """
    del yes  # accepted for §2 compliance; install is non-interactive
    src = _skills_root().resolve()
    if not src.is_dir():
        click.echo(f"no skills directory at {src}", err=True)
        raise SystemExit(1)

    base = Path(dest).expanduser() if dest else _env_skills_base()
    install_layout = None if base else _layout_installer()
    if install_layout is not None:
        raise SystemExit(install_layout(PKG, no_link=no_link, dry_run=dry_run))
    base = base or _legacy_skills_base()
    target = base / PKG

    if dry_run:
        action = "copy" if no_link else "symlink"
        click.echo(f"would {action} {src} → {target}")
        if claude_symlink:
            link = Path.home() / ".claude" / "skills" / "scitex"
            click.echo(f"would symlink {link} → {base}")
        return

    from scitex_dev.ecosystem import export_skills
    from scitex_dev.skill_registry import SkillRegistryError

    try:
        export_skills(
            base,
            package=PKG,
            source="installed",
            link=not no_link,
            force_copy=no_link,
        )
    except (SkillRegistryError, OSError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    action = "copied" if no_link else "linked"
    click.echo(f"{action} managed skills into {base}")

    if claude_symlink:
        link = Path.home() / ".claude" / "skills" / "scitex"
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink():
            link.unlink()
        if not link.exists():
            _os.symlink(base.resolve(), link, target_is_directory=True)
            click.echo(f"linked {link} → {base}")
        else:
            click.echo(
                f"warning: {link} exists and is not a symlink — skipping",
                err=True,
            )
