"""Whether the player of playtester.toml can play: its package, its login or its server. Asks no model."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

from playtester.checks import Need, Place
from playtester.errors import PlaytesterError
from playtester.install import package

TITLE = "Who plays"
ORDER = 40
FREE = "`playtester run --agent random` needs none of this"


def needs(place: Place) -> list[Need]:
    model = place.settings.agent.model if place.settings else ""
    if not model:
        return [
            Need(
                "a player", ok=False, optional=True, detail="[agent] names no `model`",
                fix='add model = "claude-haiku-5-5" under [agent], or use --agent random, which is free',
            )
        ]  # fmt: skip
    if model == "random" or model.startswith(("script:", "replay:")):
        return [Need(model, ok=True, detail="needs no model and costs nothing")]
    if model.startswith("openai:"):
        return [_server(model.partition(":")[2])]
    return _claude()


def _server(model: str) -> Need:
    from playtester.agents.openai import Server

    try:
        server = Server.from_environment()
        listed = [str(entry["id"]) for entry in server.request("/models", None, 5)["data"]]
    except PlaytesterError as error:
        return Need(
            "the model's server", ok=False, optional=True, detail=error.message, fix=error.fix or FREE
        )
    except Exception as error:  # noqa: BLE001 - whatever a server does wrong is only a line here
        text = server.hide_key(f"{type(error).__name__}: {error}")
        fix = "start it, or correct OPENAI_BASE_URL and OPENAI_API_KEY"
        return Need("the model's server", ok=False, optional=True, detail=text, fix=fix)
    if listed and model not in listed:
        fix = f"it has: {', '.join(listed[:8])}"
        return Need(
            f"the model {model}", ok=False, optional=True, detail="the server does not list it", fix=fix
        )
    return Need(f"the model {model}", ok=True)


def _program() -> str | None:
    """Claude Code: the one inside the package, as the SDK itself prefers, or the one on this machine."""
    found = importlib.util.find_spec("claude_agent_sdk")
    if found is not None and found.origin:
        inside = Path(found.origin).parent / "_bundled" / ("claude.exe" if os.name == "nt" else "claude")
        if inside.is_file():
            return str(inside)
    return shutil.which("claude")


def _claude() -> list[Need]:
    if importlib.util.find_spec("claude_agent_sdk") is None:
        fix = f"uv tool install --force {package('claude')}"
        return [Need("the package claude-agent-sdk", ok=False, optional=True, detail="for Claude", fix=fix)]
    program = _program()
    login = "a Claude login"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return [
            Need(login, ok=True, detail="ANTHROPIC_API_KEY is set. Whether it works, only a run can tell")
        ]
    if program is None:
        return [
            Need(
                login, ok=False, optional=True, detail="Claude Code not found", fix="https://code.claude.com"
            )
        ]
    try:
        asked = subprocess.run([program, "auth", "status"], capture_output=True, timeout=20, check=False)
        signed_in = asked.returncode == 0 and bool(json.loads(asked.stdout).get("loggedIn"))
    except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError):
        return [
            Need(
                login, ok=False, optional=True, detail="it could not be checked", fix=f"{program} auth status"
            )
        ]
    command = "claude" if shutil.which("claude") else program
    fix = f"{command} auth login, or set ANTHROPIC_API_KEY. {FREE}"
    return [
        Need(login, ok=signed_in, optional=True, detail="" if signed_in else "nobody is signed in", fix=fix)
    ]
