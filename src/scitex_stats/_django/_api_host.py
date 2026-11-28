#!/usr/bin/env python3
# File: src/scitex_stats/_django/_api_host.py
"""Host hooks for serving ``/api/v1/stats/`` from the standalone calculator.

A SciTeX host (the hub) answers "who is calling" for its own users. The
standalone ``scitex-stats gui`` server is a single-user local app, so its
answer is fixed: the local user, allowed to read the stats operations (every
one of them is a read-only calculation). It grants nothing outside ``stats``.
The hub never loads this module: it mounts the plugin with its own caller.
"""

from __future__ import annotations

from types import SimpleNamespace

# PS-233: scitex-sdk is the [server] extra, as for every module of _django.
try:
    from scitex_sdk.app.api_exec import ApiCaller
    from scitex_sdk.app.api_plugin import ApiPluginRef
except ImportError as exc:
    raise ImportError(
        "scitex_stats._django._api_host needs scitex-sdk, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

#: The stats plugin, mounted explicitly (no entry-point discovery needed).
STATS_API = ApiPluginRef(
    name="stats", target="scitex_stats._rest:PLUGIN", distribution="scitex-stats"
)
_LOCAL_USER = SimpleNamespace(username="local", pk="local", is_authenticated=True)


def local_caller(request) -> ApiCaller:
    """``SCITEX_API_CALLER`` of the standalone server: the local user, stats reads."""
    return ApiCaller(
        user=_LOCAL_USER, scopes=("stats:*:read",), via="session", tier="member"
    )


# EOF
