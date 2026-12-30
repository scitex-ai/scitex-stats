#!/usr/bin/env python3
# File: src/scitex_stats/_cli/mcp.py

"""MCP CLI worker functions for scitex-stats (Click-friendly, no argparse)."""

from __future__ import annotations

import json
import shutil
import sys

import click

from .. import __version__


def _list_tool_objects():
    """Return the MCP server's registered tool objects (version-robust).

    The FastMCP tool-enumeration API has churned across releases:

    - 1.x exposed ``FastMCP.list_tools()`` (removed in 2.x).
    - 2.x exposes ``FastMCP.get_tools()`` (async ``{name: Tool}`` map);
      its internal Tool exposes ``.parameters`` and ``.fn``.
    - 3.x dropped ``get_tools()``.

    The one accessor stable across every major is the in-memory
    ``fastmcp.Client`` transport, which returns MCP wire ``Tool`` objects
    exposing ``.name`` / ``.description`` / ``.input_schema``. Prefer the
    richer in-process ``get_tools()`` when present (keeps return-type
    annotations in signatures), and fall back to the client otherwise.
    """
    import asyncio

    from .._mcp import mcp

    get_tools = getattr(mcp, "get_tools", None)
    if callable(get_tools):
        tools = asyncio.run(get_tools())
        return list(tools.values()) if isinstance(tools, dict) else list(tools)

    from fastmcp import Client

    async def _collect():
        async with Client(mcp) as client:
            return await client.list_tools()

    return asyncio.run(_collect())


CLAUDE_DESKTOP_CONFIG_CLI = """{
  "mcpServers": {
    "scitex-stats": {
      "command": "/path/to/.venv/bin/scitex-stats",
      "args": ["mcp", "start"]
    }
  }
}"""

CLAUDE_DESKTOP_CONFIG_PYTHON = """{
  "mcpServers": {
    "scitex-stats": {
      "command": "/path/to/.venv/bin/python",
      "args": ["-m", "scitex_stats", "mcp", "start"]
    }
  }
}"""


def cmd_start(
    *, transport: str = "stdio", dry_run: bool = False, yes: bool = False
) -> int:
    """Start the MCP server."""
    if dry_run:
        click.echo(f"DRY RUN — would start scitex-stats MCP server (transport={transport})")
        return 0
    if not yes and not sys.stdin.isatty():
        # Non-interactive context without --yes — proceed (no prompt to wait on)
        pass
    from .._mcp import run_server

    run_server(transport=transport)
    return 0


def _style(text: str, fg: str = None, bold: bool = False) -> str:
    """Apply ANSI color styling."""
    if not sys.stdout.isatty():
        return text
    codes = {
        "green": "\033[32m",
        "cyan": "\033[36m",
        "yellow": "\033[33m",
        "magenta": "\033[35m",
        "white": "\033[37m",
        "bold": "\033[1m",
        "reset": "\033[0m",
    }
    prefix = ""
    if bold:
        prefix += codes["bold"]
    if fg and fg in codes:
        prefix += codes[fg]
    return f"{prefix}{text}{codes['reset']}" if prefix else text


def _format_schema_type(schema: dict) -> str:
    """Show the argument type and, when supplied, its alternatives and item type."""
    alternatives = schema.get("anyOf")
    if alternatives:
        return " | ".join(_format_schema_type(option) for option in alternatives)

    schema_type = schema.get("type", "any")
    if isinstance(schema_type, list):
        return " | ".join(schema_type)

    items = schema.get("items")
    if schema_type == "array" and isinstance(items, dict):
        return f"array[{_format_schema_type(items)}]"
    return schema_type


def _format_tool_signature(tool, compact: bool = False, indent: str = "  ") -> str:
    """Format tool as Python-like function signature with colors."""
    import inspect

    params = []
    # The JSON-schema attribute name differs across FastMCP majors:
    # 2.x exposes ``parameters`` on the internal Tool; the MCP wire Tool
    # exposes ``input_schema`` (2.x canonical; ``inputSchema`` on 1.x).
    # Accept any.
    schema = (
        getattr(tool, "parameters", None)
        or getattr(tool, "input_schema", None)
        or getattr(tool, "inputSchema", None)
    )
    if schema:
        props = schema.get("properties", {})
        required = schema.get("required", [])
        for name, info in props.items():
            ptype = _format_schema_type(info)
            default = info.get("default")
            name_s = _style(name, "white", bold=True)
            type_s = _style(ptype, "cyan")
            if name in required:
                params.append(f"{name_s}: {type_s}")
            elif default is not None:
                def_str = repr(default) if len(repr(default)) < 20 else "..."
                def_s = _style(f"= {def_str}", "yellow")
                params.append(f"{name_s}: {type_s} {def_s}")
            else:
                def_s = _style("= None", "yellow")
                params.append(f"{name_s}: {type_s} {def_s}")

    ret_type = ""
    if hasattr(tool, "fn") and tool.fn:
        try:
            sig = inspect.signature(tool.fn)
            if sig.return_annotation != inspect.Parameter.empty:
                ret = sig.return_annotation
                ret_name = ret.__name__ if hasattr(ret, "__name__") else str(ret)
                ret_type = f" -> {_style(ret_name, 'magenta')}"
        except Exception:
            pass

    name_s = _style(tool.name, "green")
    if compact or len(params) <= 2:
        return f"{indent}{name_s}({', '.join(params)}){ret_type}"
    else:
        param_indent = indent + "    "
        params_str = ",\n".join(f"{param_indent}{p}" for p in params)
        return f"{indent}{name_s}(\n{params_str}\n{indent}){ret_type}"


def _get_tool_module(name: str) -> str:
    """Get logical module for a tool name."""
    if "recommend" in name or "applicab" in name:
        return "auto"
    if "correct" in name:
        return "correct"
    if "posthoc" in name:
        return "posthoc"
    if "power" in name:
        return "power"
    if "effect" in name:
        return "effect_sizes"
    if "normality" in name:
        return "normality"
    if "describe" in name or "descriptive" in name:
        return "descriptive"
    if "format" in name:
        return "formatting"
    if "p_to_stars" in name:
        return "formatting"
    return "general"


def cmd_list_tools(
    *,
    verbose: int = 0,
    compact: bool = False,
    module_filter: str | None = None,
    as_json: bool = False,
) -> int:
    """List all available MCP tools."""
    tool_objects = _list_tool_objects()
    tools_by_name = {t.name: t for t in tool_objects}
    tools = list(tools_by_name.keys())

    # Group by logical module
    modules: dict[str, list[str]] = {}
    for tool_name in sorted(tools):
        module = _get_tool_module(tool_name)
        modules.setdefault(module, []).append(tool_name)

    if module_filter:
        module_filter = module_filter.lower()
        if module_filter not in modules:
            error = f"Unknown module '{module_filter}'"
            available = sorted(modules)
            if as_json:
                click.echo(json.dumps({"error": error, "available_modules": available}))
            else:
                click.echo(f"ERROR: {error}")
                click.echo(f"Available modules: {', '.join(available)}")
            return 1
        modules = {module_filter: modules[module_filter]}

    total = sum(len(tool_names) for tool_names in modules.values())
    if as_json:
        output = {
            "name": "scitex-stats",
            "total": total,
            "modules": {},
        }
        for mod, tool_list in modules.items():
            output["modules"][mod] = {
                "count": len(tool_list),
                "tools": tool_list,
            }
        click.echo(json.dumps(output, indent=2))
        return 0

    click.echo(_style("SciTeX Stats MCP: scitex-stats", "cyan", bold=True))
    click.echo(f"Tools: {total} ({len(modules)} modules)\n")

    for module in sorted(modules.keys()):
        mod_tools = sorted(modules[module])
        click.echo(_style(f"{module}: {len(mod_tools)} tools", "green", bold=True))
        for tool_name in mod_tools:
            tool_obj = tools_by_name.get(tool_name)

            if verbose == 0:
                click.echo(f"  {tool_name}")
            elif verbose == 1:
                sig = (
                    _format_tool_signature(tool_obj, compact=compact)
                    if tool_obj
                    else f"  {tool_name}"
                )
                click.echo(sig)
            elif verbose == 2:
                sig = (
                    _format_tool_signature(tool_obj, compact=compact)
                    if tool_obj
                    else f"  {tool_name}"
                )
                click.echo(sig)
                if tool_obj and tool_obj.description:
                    desc = tool_obj.description.split("\n")[0].strip()
                    click.echo(f"    {desc}")
                click.echo()
            else:
                sig = (
                    _format_tool_signature(tool_obj, compact=compact)
                    if tool_obj
                    else f"  {tool_name}"
                )
                click.echo(sig)
                if tool_obj and tool_obj.description:
                    for line in tool_obj.description.strip().split("\n"):
                        click.echo(f"    {line}")
                click.echo()
        click.echo()

    return 0


def cmd_doctor() -> int:
    """Check MCP server health and configuration."""
    click.echo(f"scitex-stats {__version__}\n")
    click.echo("Health Check")
    click.echo("=" * 40)

    checks = []

    try:
        import fastmcp

        checks.append(("fastmcp", True, fastmcp.__version__))
    except ImportError:
        checks.append(("fastmcp", False, "not installed"))

    try:
        tool_count = len(_list_tool_objects())
        checks.append(("MCP server", True, f"{tool_count} tools"))
    except Exception as e:
        checks.append(("MCP server", False, str(e)))

    scitex_path = shutil.which("scitex-stats")
    if scitex_path:
        checks.append(("CLI", True, scitex_path))
    else:
        checks.append(("CLI", False, "not in PATH"))

    all_ok = True
    for name, ok, info in checks:
        status = "+" if ok else "x"
        if not ok:
            all_ok = False
        click.echo(f"  {status} {name}: {info}")

    click.echo()
    if all_ok:
        click.echo("All checks passed!")
    else:
        click.echo("Some checks failed. Run 'pip install --upgrade scitex-stats' to fix.")

    return 0 if all_ok else 1


def cmd_config(*, as_json: bool = False) -> int:
    """Show Claude Desktop configuration snippet."""
    scitex_path = shutil.which("scitex-stats")

    if as_json:
        import json as _json

        payload = {
            "package": "scitex-stats",
            "version": __version__,
            "installation_path": scitex_path,
            "config_paths": {
                "macos": "~/Library/Application Support/Claude/claude_desktop_config.json",
                "linux": "~/.config/Claude/claude_desktop_config.json",
            },
            "snippets": {
                "cli": CLAUDE_DESKTOP_CONFIG_CLI,
                "python_module": CLAUDE_DESKTOP_CONFIG_PYTHON,
            },
        }
        click.echo(_json.dumps(payload, indent=2))
        return 0

    click.echo(f"scitex-stats {__version__}\n")
    click.echo("Add this to your Claude Desktop config file:\n")
    click.echo("  macOS: ~/Library/Application Support/Claude/claude_desktop_config.json")
    click.echo("  Linux: ~/.config/Claude/claude_desktop_config.json\n")

    if scitex_path:
        click.echo(f"Your installation path: {scitex_path}\n")

    click.echo("Option 1: CLI command (replace path with your installation)")
    click.echo(CLAUDE_DESKTOP_CONFIG_CLI)
    click.echo("\nOption 2: Python module (replace path with your installation)")
    click.echo(CLAUDE_DESKTOP_CONFIG_PYTHON)
    return 0


# EOF
