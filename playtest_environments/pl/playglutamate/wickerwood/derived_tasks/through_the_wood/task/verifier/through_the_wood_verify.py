"""Makes the recorded picks again from the start. Only this decides how far the run came."""

from __future__ import annotations

import json
from pathlib import Path

from through_the_wood_rules import MAX_PICKS, new_game
from wickerwood.engine import FLOORS
from wickerwood.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, PICK

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
# Floors that get a line of their own in the verdict, with what waits there.
MARKS = {1: "the first fight", 7: "the first charm", 14: "the second charm", 19: "the last rest"}


def play(picks: object) -> tuple[int, Replay]:
    """Raises ValueError for anything that the session could not have written."""
    if not isinstance(picks, list) or len(picks) > MAX_PICKS:
        raise ValueError(f"the record is not a list of at most {MAX_PICKS} picks")
    game = new_game()
    start, steps = game.state(), []
    for count, number in enumerate(picks, 1):
        action = Action(PICK, args={"number": number})
        result = game.step(action)
        if not result.changed:
            raise ValueError(f"pick {count} was not possible")
        steps.append(ReplayStep(action, result.state))
    return game.game.floors_cleared, Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), game.status()
    )


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        floors, replay = play(json.loads(path.read_bytes())["picks"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        return Verdict(passed=False, reward=0.0, summary=f"there is no valid record: {error}"), None
    won = replay.outcome is Status.WON
    end = {Status.WON: "beat the Feller", Status.LOST: "lost", Status.PLAYING: "stopped before the end"}
    verdict = Verdict(
        passed=won,
        reward=round(floors / FLOORS, 3),
        summary=f"{end[replay.outcome]}, {floors} of {FLOORS} floors cleared",
        checks=(
            *(Check(f"floor {floor} cleared, {what}", floors >= floor) for floor, what in MARKS.items()),
            Check(f"floor {FLOORS} cleared, the Feller", won),
        ),
        metrics={"floors_cleared": floors, "floors": FLOORS, "picks": len(replay.steps)},
    )
    return verdict, replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
