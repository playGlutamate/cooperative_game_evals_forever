"""Flies every recorded launch again. Only these flights decide who won."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from by_eye_rules import LAUNCH_BUDGET, move_on, play
from perihelion.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, LEVELS, PerihelionEnv

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 100_000
LOG_CHECK = "launch log is valid"


class InvalidLogError(ValueError):
    """The log is not one the session could have written."""


def read_log(path: Path) -> list[tuple[object, object]]:
    if not path.is_file():
        raise InvalidLogError("session.json is missing")
    if path.stat().st_size > MAX_BYTES:
        raise InvalidLogError("session.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise InvalidLogError("session.json is not valid JSON") from error
    launches = data.get("launches") if isinstance(data, dict) else None
    if not isinstance(launches, list) or any(not isinstance(a, list) or len(a) != 2 for a in launches):
        raise InvalidLogError("session.json has no list of [angle, power] pairs")
    if len(launches) > LAUNCH_BUDGET:
        raise InvalidLogError(f"{len(launches)} launches is over the budget of {LAUNCH_BUDGET}")
    return [(angle, power) for angle, power in launches]


def replay_log(launches: list[tuple[object, object]]) -> Replay:
    env = PerihelionEnv()
    initial = env.state()
    steps: list[ReplayStep] = []
    for angle, power in launches:
        if env.status() is Status.WON:
            raise InvalidLogError("the log continues after the game was won")
        # Opening the next level is a step of its own, so that the environment can play the replay back.
        if move_on(env):
            steps.append(ReplayStep(Action("next"), env.state()))
        try:
            result = play(env, angle, power)
        except ValueError as error:
            raise InvalidLogError(str(error)) from error
        last = result.state["launches"][-1]
        action = Action("launch", args={"angle": last["angle"], "power": last["power"]})
        steps.append(ReplayStep(action, result.state, result.message))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), env.status())


def judge(replay: Replay) -> Verdict:
    launches = replay.steps[-1].state["launches"] if replay.steps else []
    best = [
        max((len(a["rings"]) for a in launches if a["level"] == n), default=0)
        for n in range(1, len(LEVELS) + 1)
    ]
    used = Counter(a["level"] for a in launches)
    cleared = [got == len(level.rings) for got, level in zip(best, LEVELS, strict=True)]
    won = replay.outcome is Status.WON
    summary = f"cleared {sum(cleared)} of {len(LEVELS)} levels in {len(launches)} launches"
    total = sum(len(level.rings) for level in LEVELS)
    return Verdict(
        passed=won,
        # All rings of all levels means a win, so partial credit always stays below 1.
        reward=1.0 if won else round(sum(best) / total, 3),
        summary=summary,
        checks=(
            Check(LOG_CHECK, passed=True),
            *(
                Check(f"level {n} is cleared", passed=ok, detail=f"best flight threaded {got} rings")
                for n, (ok, got) in enumerate(zip(cleared, best, strict=True), 1)
            ),
        ),
        metrics={
            "launches_used": len(launches),
            "launch_budget": LAUNCH_BUDGET,
            "levels_cleared": sum(cleared),
            "launches_per_level": [used[n] for n in range(1, len(LEVELS) + 1)],
            "best_rings_per_level": best,
        },
    )


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        replay = replay_log(read_log(path))
    except InvalidLogError as error:
        checks = (Check(LOG_CHECK, passed=False, detail=str(error)),)
        return Verdict(passed=False, reward=0.0, summary=f"invalid log: {error}", checks=checks), None
    return judge(replay), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
