"""Plays the recorded orders again from the start. Only this replay decides how many people are left."""

from __future__ import annotations

import json
from pathlib import Path

from island_rules import ISLAND_SEED, MAX_ORDERS
from neapholm.engine import GOAL, NAMES, NIGHTS, Craft
from neapholm.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, Neapholm

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 1_000_000
LOG_CHECK = "order log is valid"
LAST_CHECK = "somebody lives through every night"
GOAL_CHECK = f"{GOAL} people on the last morning"


class InvalidLogError(ValueError):
    """The log is not one the session could have written."""


def read_log(path: Path) -> list[Action]:
    if not path.is_file():
        raise InvalidLogError("session.json is missing")
    if path.stat().st_size > MAX_BYTES:
        raise InvalidLogError("session.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise InvalidLogError("session.json is not valid JSON") from error
    orders = data.get("orders") if isinstance(data, dict) else None
    if not isinstance(orders, list) or len(orders) > MAX_ORDERS:
        raise InvalidLogError(f"session.json needs a list of at most {MAX_ORDERS} orders")
    return [read_order(order) for order in orders]


def read_order(order: object) -> Action:
    args = order.get("args") if isinstance(order, dict) else None
    if not isinstance(order, dict) or not isinstance(order.get("name"), str) or not isinstance(args, dict):
        raise InvalidLogError("the log holds something that is not an order")
    allowed: dict[str, list[str]] = {"tile": list(NAMES), "craft": list(Craft)}
    if any(what not in allowed.get(key, []) for key, what in args.items()):
        raise InvalidLogError("an order has an argument that is neither a tile nor a craft")
    return Action(order["name"], args=args)


def replay_log(orders: list[Action]) -> Replay:
    game = Neapholm()
    initial = game.reset(ISLAND_SEED)
    steps: list[ReplayStep] = []
    for number, action in enumerate(orders):
        result = game.step(action)
        if not result.changed:
            raise InvalidLogError(f"order {number + 1} is not possible: {result.message}")
        steps.append(ReplayStep(action, result.state, result.message))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), game.status())


def judge(replay: Replay) -> Verdict:
    last: JsonObject = replay.steps[-1].state if replay.steps else replay.initial_state
    nights, people = int(last["night"]), int(last["hands"])
    lasted = nights == NIGHTS and people > 0
    won = replay.outcome is Status.WON
    # Three people can sit the game out in the hall, so only the ones above three earn more than a little.
    partial = 0.1 * nights / NIGHTS + (0.8 * max(0, people - 3) / (GOAL - 3) if lasted else 0.0)
    summary = f"{people} of {GOAL} people after night {nights} of {NIGHTS}"
    return Verdict(
        passed=won,
        reward=1.0 if won else round(min(partial, 0.9), 3),
        summary=summary,
        checks=(
            Check(LOG_CHECK, passed=True),
            Check(LAST_CHECK, passed=lasted, detail=f"{nights} nights"),
            Check(GOAL_CHECK, passed=won, detail=summary),
        ),
        metrics={
            "people": people,
            "most_people": max(int(s.state["hands"]) for s in replay.steps) if replay.steps else people,
            "nights": nights,
            "ships": int(last["ships"]),
            "crafts": last["known"],
            "lighthouse_stages": int(last["stages"]),
            "dykes": sum(tile[2] == "dyke" for tile in last["tiles"].values()),
            "orders": len(replay.steps),
        },
    )


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        replay = replay_log(read_log(path))
    except InvalidLogError as error:
        reason = str(error)
        checks = (Check(LOG_CHECK, passed=False, detail=reason), Check(GOAL_CHECK, passed=False))
        return Verdict(passed=False, reward=0.0, summary=f"invalid log: {reason}", checks=checks), None
    return judge(replay), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
