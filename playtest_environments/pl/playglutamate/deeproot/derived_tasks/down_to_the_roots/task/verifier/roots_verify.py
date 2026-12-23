"""Plays every recorded step again in a fresh world. Only this decides what was reached."""

from __future__ import annotations

import json
from pathlib import Path

from deeproot.engine import Game
from deeproot.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from roots_rules import FIRST_DAY, GOALS, SEED, START, STEPS, play_first_day

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
REPLAY_STATES = 60


def play(steps: object) -> tuple[Game, Replay]:
    """Raises ValueError for anything that the session could not have written."""
    if not isinstance(steps, list) or len(steps) > STEPS:
        raise ValueError(f"the record is not a list of at most {STEPS} steps")
    game = Game(SEED)
    play_first_day(game)
    start, states = game.to_json(), []
    actions = [{"name": name, "args": args} for name, args in FIRST_DAY]
    every = max(1, -(-len(steps) // REPLAY_STATES))
    for number, step in enumerate(steps, 1):
        if not (
            isinstance(step, list)
            and len(step) == 2
            and isinstance(step[0], str)
            and isinstance(step[1], dict)
        ):
            raise ValueError(f"step {number} is not an action")
        if game.status != "playing":
            raise ValueError("the record goes on after the end")
        name, args = step
        game.step(name, args)
        actions.append({"name": name, "args": args})
        if number % every == 0 or number == len(steps):
            states.append(ReplayStep(Action(name, 0, args), game.to_json(), game.message))
    outcome = Status.WON if game.status == "won" else Status.LOST
    # These are some of the states. `run` has every action, so that a film can be made of all of it.
    meta: JsonObject = {"resimulate": False, "run": {"seed": SEED, "actions": actions}}
    return game, Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(states), outcome, meta)


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        game, replay = play(json.loads(path.read_bytes())["steps"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        return Verdict(passed=False, reward=0.0, summary=f"there is no valid record: {error}"), None
    reached = [goal for goal in GOALS if goal in game.milestones]
    if game.status == "won":
        end = f"the tree bloomed at step {game.step_count}"
    elif game.status == "lost":
        end = f"died at step {game.step_count}"
    else:
        end = f"stopped at step {game.step_count}"
    verdict = Verdict(
        passed=len(reached) == len(GOALS),
        reward=round(len(reached) / len(GOALS), 3),
        summary=f"{len(reached)} of {len(GOALS)} goals, {end}",
        checks=tuple(Check(goal, goal in reached) for goal in GOALS),
        metrics={
            "steps": game.step_count,
            "steps_after_the_first_day": game.step_count - START,
            "alive": game.status != "lost",
            "galls_cut": 4 - game.galls_left,
            "health": game.players[0].health,
            "food": game.players[0].food,
        },
    )
    return verdict, replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
