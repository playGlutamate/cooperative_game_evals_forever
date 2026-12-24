"""Reads `playtester.toml`. A stand-in: agent 2 owns what the settings are."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playtester.errors import PlaytesterError

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

FILE = "playtester.toml"


@dataclass(frozen=True)
class Settings:
    """`folder` holds playtester.toml. Every path in the settings starts from there."""

    folder: Path
    game: dict[str, Any] = field(default_factory=dict)
    agent: dict[str, Any] = field(default_factory=dict)
    container: dict[str, Any] = field(default_factory=dict)


def find(start: Path) -> Path | None:
    """The settings file in `start` or the nearest folder above it."""
    start = start.resolve()
    return next((f / FILE for f in (start, *start.parents) if (f / FILE).is_file()), None)


def load(start: Path) -> Settings:
    file = find(start)
    if file is None:
        raise PlaytesterError(f"there is no {FILE} here", "playtester init")
    try:
        # Windows editors may put a mark at the start, which TOML does not allow.
        values = tomllib.loads(file.read_text(encoding="utf-8-sig"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise PlaytesterError(f"{file} cannot be read: {error}", "correct that line") from error
    parts = {name: values.get(name, {}) for name in ("game", "agent", "container")}
    if wrong := [name for name, part in parts.items() if not isinstance(part, dict)]:
        raise PlaytesterError(
            f"{file}: `{wrong[0]}` must be a table", f"write [{wrong[0]}] on a line of its own"
        )
    return Settings(file.parent, **parts)
