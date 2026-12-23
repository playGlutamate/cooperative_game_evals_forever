"""The names people type for models, and which harness runs each of them.

`claude-opus-5-6` runs in the Claude Agent SDK. `openai:<name>` runs in our own loop against any server that
speaks the OpenAI Chat Completions API. A seat remembers its harness, because a model can do better in one
than in another.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from urllib.parse import urlsplit

from core.errors import UsageError
from interfaces import CLAUDE_HARNESS, PlayerModel

OPENAI_HARNESS = "openai-chat"
PREFIXES = {"claude": CLAUDE_HARNESS, "openai": OPENAI_HARNESS}
OPENAI_URL = "https://api.openai.com/v1"

MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]*")
NOT_IN_FOLDERS = re.compile(r"[^A-Za-z0-9._\[\]-]+")
CLAUDE_FAMILY = re.compile(r"claude|opus|sonnet|haiku|fable", re.IGNORECASE)
VERSUS, TOGETHER = "_vs_", "_and_"


def openai_url() -> str:
    return (os.environ.get("OPENAI_BASE_URL") or OPENAI_URL).rstrip("/")


def _server() -> str:
    """Addresses can be private, so a record only says whether it was OpenAI's own server."""
    official = urlsplit(OPENAI_URL).hostname
    return str(official) if urlsplit(openai_url()).hostname == official else "other"


def seat(typed: str, effort: str = "default") -> PlayerModel:
    prefix, colon, rest = typed.partition(":")
    harness = PREFIXES.get(prefix) if colon else None
    name = rest if harness else typed
    # Names such as qwen/qwen3:8b are normal elsewhere, but a rollout folder is named after the model.
    label = NOT_IN_FOLDERS.sub("-", name).strip("-") if harness == OPENAI_HARNESS else name
    if not MODEL_NAME.fullmatch(label) or VERSUS in label or TOGETHER in label:
        hint = "" if harness else f". If it is not a Claude model, write openai:{typed}"
        raise UsageError(f"{typed!r} cannot be used as a folder name{hint}")
    if harness == OPENAI_HARNESS:
        return PlayerModel(label, effort, harness, name if name != label else None, _server())
    return PlayerModel(label, effort)


def refuse_unknown_family(typed: Iterable[str]) -> None:
    """Catches `--model gpt-5`, which would otherwise be sent to Claude Code and fail much later."""
    for name in typed:
        if name.partition(":")[0] not in PREFIXES and not CLAUDE_FAMILY.search(name):
            raise UsageError(
                f"{name!r} does not look like a Claude model. For a server that speaks the OpenAI API, write "
                f"openai:{name} (see docs/models.md). If it really is a Claude model, write claude:{name}"
            )


def harness_label(lineup: Iterable[PlayerModel]) -> str:
    """One name if every seat used the same harness, or else each of them once."""
    return "+".join(sorted({p.harness for p in lineup}))
