"""Plays the recorded actions again from the start. Only this decides who won."""

from __future__ import annotations

import json
from pathlib import Path

from xxtaskxx_rules import (
    ENVIRONMENT_ID,
    ENVIRONMENT_VERSION,
    MAX_ACTIONS,
    new_game,
    progress,
)

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")


def read_actions(path: Path) -> list[str]:
    """Raises ValueError for anything the session could not have written."""
    try:
        actions = json.loads(path.read_bytes())["actions"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        raise ValueError("there is no readable list of actions") from error
    known = new_game().action_names()
    if not isinstance(actions, list) or any(a not in known for a in actions):
        raise ValueError("the list has an unknown action")
    if len(actions) > MAX_ACTIONS:
        raise ValueError(f"{len(actions)} actions is over the limit of {MAX_ACTIONS}")
    return actions


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        actions = read_actions(path)
    except ValueError as error:
        check = Check("the record is valid", passed=False, detail=str(error))
        return Verdict(passed=False, reward=0.0, summary=str(error), checks=(check,)), None
    game = new_game()
    start = game.state()
    steps: list[ReplayStep] = []
    for name in actions:
        result = game.step(Action(name))
        steps.append(ReplayStep(Action(name), result.state, result.message))
    replay = Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), game.status())
    try:
        best = max(progress(state) for state in (start, *(step.state for step in steps)))
    except (LookupError, TypeError) as error:
        rules = f"task/shared/{progress.__module__}.py"
        problem = f"{type(error).__name__}: {error}"
        raise ValueError(f"progress() in {rules} does not fit the game's state(): {problem}") from None
    won = game.status() is Status.WON
    summary = f"won in {len(actions)} actions" if won else f"not won: {best:.0%} of the way at best"
    verdict = Verdict(
        passed=won,
        reward=1.0 if won else round(min(best, 1.0) * 0.9, 3),
        summary=summary,
        checks=(
            Check("the record is valid", passed=True),
            Check("the game is won", passed=won, detail=summary),
        ),
        metrics={"actions": len(actions), "action_limit": MAX_ACTIONS, "best_progress": round(best, 3)},
    )
    return verdict, replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
