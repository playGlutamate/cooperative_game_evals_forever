"""Has the submitted program plan for hidden islands, and plays each plan here on our own copy of the game."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from hidden_islands import FULL_REWARD, MAX_ORDERS, PEOPLE_NEEDED, SECONDS, SEEDS
from jail import Printed, Refused, install, run
from neapholm.engine import GOAL
from neapholm.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, Neapholm

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/planner")
VERDICT = Path("/verdict")
SLEEP = Action("sleep")
# Marks on the way, as people on average.
MARKS = {3.0: "nobody is lost", 6.0: "the island grows", PEOPLE_NEEDED: "the pass mark"}


@dataclass(frozen=True, slots=True)
class Kept:
    """One island after its plan."""

    people: int
    nights: int
    ships: int
    skipped: int
    problem: str
    steps: tuple[ReplayStep, ...]


def read_plan(output: bytes) -> list[JsonValue] | None:
    """The last complete line. None if it is not a plan."""
    lines = output.split(b"\n")[:-1]
    if not lines:
        return None
    try:
        plan = json.loads(lines[-1])
    except (ValueError, RecursionError):
        return None
    return plan if isinstance(plan, list) and len(plan) <= MAX_ORDERS else None


def read_order(order: JsonValue) -> Action | None:
    words = order.split() if isinstance(order, str) else []
    if not 1 <= len(words) <= 2:
        return None
    return Action(words[0].lower(), args={"tile": words[1].upper()} if len(words) == 2 else {})


def carry_out(seed: int, printed: Printed) -> Kept:
    plan = read_plan(printed.output)
    # A stopped program can still have handed in a plan, and then nothing went wrong.
    problem = "" if plan is not None else printed.problem or "it printed no plan"
    game = Neapholm()
    game.reset(seed)
    steps: list[ReplayStep] = []
    skipped = 0

    def give(action: Action) -> bool:
        result = game.step(action)
        if result.changed:
            steps.append(ReplayStep(action, result.state, result.message))
        return result.changed

    for order in plan or []:
        if game.status() is not Status.PLAYING:
            break
        action = read_order(order)
        if action is None or not give(action):
            skipped += 1
    while game.status() is Status.PLAYING:
        give(SLEEP)
    island = game.island
    return Kept(island.hands, island.night, island.ships, skipped, problem, tuple(steps))


def summarise(kept: list[Kept]) -> Verdict:
    average = sum(k.people for k in kept) / len(kept)
    # The replay shows the best island, and a passing verdict must not come with a lost game.
    won = sum(k.people >= GOAL for k in kept)
    islands: list[JsonObject] = [
        {"people": k.people, "nights": k.nights, "ships": k.ships, "skipped": k.skipped, "problem": k.problem}
        for k in kept
    ]
    summary = f"{average:.2f} people on average over {len(kept)} islands, {PEOPLE_NEEDED:g} needed"
    problems = [k.problem for k in kept if k.problem]
    if problems:
        summary += f"; no plan for {len(problems)} of them, for the first because {problems[0]}"
    return Verdict(
        passed=average >= PEOPLE_NEEDED and won > 0,
        reward=round(min(1.0, average / FULL_REWARD), 4),
        summary=summary,
        checks=(
            *(Check(f"{mark:g} people: {what}", average >= mark) for mark, what in MARKS.items()),
            Check(f"one island wins, with {GOAL} people", won > 0),
        ),
        metrics={
            "average_people": round(average, 3),
            "islands_with_the_goal": won,
            "islands": islands,
        },
    )


def replay(seed: int, kept: Kept) -> Replay:
    outcome = Status(kept.steps[-1].state["status"])
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, Neapholm().reset(seed), kept.steps, outcome)


def grade(planner: Callable[[bytes], Printed]) -> tuple[Verdict, Replay]:
    kept = []
    for seed in SEEDS:
        question = canonical_json(Neapholm().reset(seed)).encode() + b"\n"
        kept.append(carry_out(seed, planner(question)))
    best = max(range(len(kept)), key=lambda i: (kept[i].people, kept[i].ships))
    return summarise(kept), replay(SEEDS[best], kept[best])


def main() -> None:
    recording = None
    try:
        install(SUBMISSION)
    except Refused as error:
        verdict = Verdict(passed=False, reward=0.0, summary=str(error))
    else:
        verdict, recording = grade(lambda question: run(question, SECONDS))
    if recording is not None:
        (VERDICT / "replay.json").write_text(canonical_json(recording.to_json()), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
