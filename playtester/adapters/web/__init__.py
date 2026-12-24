"""A web page needs no adapter. This only finds out how the page is opened."""

from __future__ import annotations

import contextlib
import html
import json
import re
from pathlib import Path
from typing import Any

# Where the usual tools serve a page while one works on it, looked for in this order.
PORTS = {"vite": 5173, "parcel": 1234, "webpack-dev-server": 8080, "next": 3000, "react-scripts": 3000}
OTHER_PORT = 8080
# What tools write before a person has chosen a title.
EMPTY_TITLES = ("Document", "Vite App", "Vite + TS", "React App")
SCRIPTS = ("dev", "start", "serve")
RUNNERS = {"pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lock": "bun", "bun.lockb": "bun"}

SERVED = """\
[game]
name = "{name}"
# The command that starts the page's server, and the address that it prints. Correct them if they differ.
command = "COMMAND"
url = "http://localhost:PORT"
way = "screen"
"""
FILE = """\
[game]
name = "{name}"
# The page. If it needs a server, write the address here, and the command that starts it as `command`.
url = "index.html"
"""


def _package(root: Path) -> dict[str, Any]:
    try:
        values = json.loads((root / "package.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return values if isinstance(values, dict) else {}


def name(root: Path) -> str | None:
    """The page's title, which a person wrote for players, or else the package's name."""
    with contextlib.suppress(OSError):
        page = (root / "index.html").read_text(encoding="utf-8", errors="replace")
        title = re.search(r"<title[^>]*>([^<]*)</title>", page, re.IGNORECASE)
        words = " ".join(html.unescape(title[1]).split()) if title else ""
        if words and words not in EMPTY_TITLES:
            return words
    called = _package(root).get("name")
    return called if isinstance(called, str) else None


def settings(root: Path) -> str:
    package = _package(root)
    scripts = package.get("scripts") or {}
    script = next((name for name in SCRIPTS if name in scripts), None)
    if script is None:
        return FILE
    used = {**(package.get("dependencies") or {}), **(package.get("devDependencies") or {})}
    port = next((number for tool, number in PORTS.items() if tool in used), OTHER_PORT)
    runner = next((name for lock, name in RUNNERS.items() if (root / lock).exists()), "npm")
    return SERVED.replace("COMMAND", f"{runner} run {script}").replace("PORT", str(port))
