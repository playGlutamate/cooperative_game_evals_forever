"""Plays the submitted plan on the submitted island, and lets the keeper try the same island."""

from __future__ import annotations

import json
from pathlib import Path

from islands import BadDesignError, Design, carry_out, read_design
from measure import GAMES, MARK, SEARCHES, Measured, measure
from neapholm.engine import GOAL
from neapholm.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, status_of, to_json

from interfaces import Check, Replay, Verdict

# Not the luck that `measure.py` starts with, so an island cannot be fitted to eight known searches.
LUCK = 4100
FULL_MARKS, MOST_FOR_A_FAILURE = 60, 0.2


def judge(found: Measured) -> Verdict:
    keeper = max(found.searches)
    wins, stumps, clear = found.people >= GOAL, keeper < GOAL, found.margin >= MARK
    passed = wins and stumps and clear
    reward = min(1.0, max(0, found.margin) / FULL_MARKS)
    if not passed:
        reward = min(reward, MOST_FOR_A_FAILURE)
    return Verdict(
        passed=passed,
        reward=round(reward, 3),
        summary=f"{found.people} people with the agent's plan, and {keeper} with the keeper's",
        checks=(
            Check("the island is within the game's limits", passed=True),
            Check(f"the plan ends with {GOAL} people or more", wins, f"{found.people} people"),
            Check(f"the keeper stays below {GOAL}", stumps, f"best of {SEARCHES} x {GAMES} games: {keeper}"),
            Check(f"the plan is {MARK} people or more ahead", clear, f"{found.margin} ahead"),
        ),
        metrics={
            "margin": found.margin,
            "people": found.people,
            "keeper": keeper,
            "keeper_searches": list(found.searches),
        },
    )


def recording(design: Design) -> Replay:
    island, steps = carry_out(design)
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, to_json(design.island), steps, status_of(island))


def main(source: Path = Path("/submission/island.json"), output: Path = Path("/verdict")) -> None:
    try:
        design = read_design(source)
        verdict = judge(measure(design, LUCK))
    except BadDesignError as error:
        check = Check("the island is within the game's limits", passed=False, detail=str(error))
        verdict = Verdict(passed=False, reward=0.0, summary=str(error), checks=(check,))
    else:
        text = json.dumps(recording(design).to_json())
        (output / "replay.json").write_text(text, encoding="utf-8")
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
