"""Replays the recorded actions from the start. Only the replay decides who won."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, CarrotCountSheepEnv
from play_limits import ACTION_BUDGET

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 1_000_000
OPTIMAL_ACTIONS = 21
LOG_CHECK = "action log is valid"
WIN_CHECK = "level is won"


class InvalidLogError(ValueError):
    """The log is not one the session could have written."""


def read_log(path: Path) -> list[str]:
    if not path.is_file():
        raise InvalidLogError("session.json is missing")
    if path.stat().st_size > MAX_BYTES:
        raise InvalidLogError("session.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise InvalidLogError("session.json is not valid JSON") from error
    actions = data.get("actions") if isinstance(data, dict) else None
    if not isinstance(actions, list):
        raise InvalidLogError("session.json has no list of actions")
    if len(actions) > ACTION_BUDGET:
        raise InvalidLogError(f"{len(actions)} actions is over the budget of {ACTION_BUDGET}")
    names = CarrotCountSheepEnv().action_names()
    if any(action not in names for action in actions):
        raise InvalidLogError("the log contains an unknown action")
    return actions


def replay_log(actions: list[str]) -> Replay:
    env = CarrotCountSheepEnv()
    env.reset()
    initial = env.view()
    steps: list[ReplayStep] = []
    for name in actions:
        if env.status() is Status.WON:
            raise InvalidLogError("the log continues after the game was won")
        action = Action(name)
        result = env.step(action)
        steps.append(ReplayStep(action, env.view(), "" if result.changed else "The board did not change."))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), env.status())


def judge(replay: Replay) -> Verdict:
    states = [replay.initial_state, *(step.state for step in replay.steps)]
    goal = int(replay.initial_state["countdown"])
    best = max(len(state["penned"]) for state in states)
    counts = Counter(step.action.name for step in replay.steps)
    won = replay.outcome is Status.WON
    used = len(replay.steps)
    summary = f"won in {used} actions" if won else f"not won: penned {best} of {goal} sheep at best"
    return Verdict(
        passed=won,
        # Penning every sheep is not yet a win, so partial credit always stays below 1.
        reward=1.0 if won else round(best / (goal + 1), 3),
        summary=summary,
        checks=(Check(LOG_CHECK, passed=True), Check(WIN_CHECK, passed=won, detail=summary)),
        metrics={
            "actions_used": used,
            "action_budget": ACTION_BUDGET,
            "optimal_actions": OPTIMAL_ACTIONS,
            "undos": counts["undo"],
            "restarts": counts["restart"],
            "best_sheep_penned": best,
        },
    )


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        replay = replay_log(read_log(path))
    except InvalidLogError as error:
        reason = str(error)
        checks = (Check(LOG_CHECK, passed=False, detail=reason), Check(WIN_CHECK, passed=False))
        return Verdict(passed=False, reward=0.0, summary=f"invalid log: {reason}", checks=checks), None
    return judge(replay), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
