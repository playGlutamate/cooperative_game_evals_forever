"""`playtester improve`: what to change in the game, after what its players felt."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from playtester.taste.contract import IMPROVEMENTS_FILE, Improvement

MODEL = "claude-opus-5-6"


def improve(
    run_folder: Path | Sequence[Path], game_folder: Path, model: str = MODEL
) -> tuple[Improvement, ...]:
    """Asks the model, writes improvements.json and improvements.md into the run, the last one of several."""
    raise NotImplementedError


def load_improvements(run_folder: Path) -> tuple[Improvement, ...]:
    """Most useful first. Empty if nothing was proposed, or if nobody has asked yet: then there is no file."""
    path = run_folder / IMPROVEMENTS_FILE
    if not path.is_file():
        return ()
    return tuple(
        _improvement(entry) for entry in json.loads(path.read_text(encoding="utf-8"))["improvements"]
    )


def _improvement(entry: dict[str, Any]) -> Improvement:
    words = {key: str(entry[key]) for key in ("title", "problem", "change", "effort", "check")}
    return Improvement(
        **words,
        files=tuple(map(str, entry["files"])),
        moments=tuple(map(int, entry["moments"])),
        helps=tuple(map(str, entry["helps"])),
    )
