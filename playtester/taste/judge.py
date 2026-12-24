"""Another agent reads the whole session and marks where the player felt something."""

from __future__ import annotations

from pathlib import Path

from playtester.taste.contract import Taste

JUDGE_MODEL = "claude-opus-5-6"


def judge(run_folder: Path, model: str = JUDGE_MODEL) -> Taste:
    """Read the session in `run_folder`, write taste.json beside it and return it."""
    raise NotImplementedError


def load_taste(run_folder: Path) -> Taste | None:
    """The taste.json of a run, or None if it was not judged yet."""
    raise NotImplementedError
