"""What the session enforces and the verifier checks again."""

from __future__ import annotations

import json
from pathlib import Path

from deeproot.blocks import MILESTONES
from deeproot.engine import MAX_STEPS, Game

SEED = 5
GOALS = MILESTONES[4:]
# The attempt begins at the first dawn. The day before is the solution of `first_night`.
RECORD = Path(__file__).with_name("first_day.json")
FIRST_DAY: list[list[object]] = json.loads(RECORD.read_text(encoding="utf-8"))
START = len(FIRST_DAY)
STEPS = MAX_STEPS - START


def play_first_day(game: Game) -> None:
    for name, args in FIRST_DAY:
        game.step(name, args)  # type: ignore[arg-type]
