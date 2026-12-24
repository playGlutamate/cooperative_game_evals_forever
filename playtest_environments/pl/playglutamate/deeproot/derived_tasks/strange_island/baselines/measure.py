"""Plays every bot on the same open islands, by the rules of the grader but without the jail.

uv run python <path to this file> [islands]      # writes results.json; 200 islands take about half an hour
"""

from __future__ import annotations

import importlib.util
import json
import multiprocessing
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from lazy import LAZY, SOLUTION, TASK, Knows  # noqa: E402

# isort: split
from island import Island, rules_of  # noqa: E402

# Islands 0 to 99 were for building the bots, and 1000 to 1199 for deciding whether to build the task.
FIRST = 2000
BOTS = ("given", *LAZY, "adapts", "knows")


def given() -> Any:
    spec = importlib.util.spec_from_file_location("given_bot", TASK / "workspace" / "bot" / "bot.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Bot()


def play(job: tuple[str, int]) -> dict[str, Any]:
    name, number = job
    game = Island(number, rules_of(number))
    bot = (
        given()
        if name == "given"
        else Knows(game.rules)
        if name == "knows"
        else (LAZY | {"adapts": SOLUTION})[name]()
    )
    spoiled, end = 0, "the last step"
    while game.status == "playing":
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        spoiled += any(event["kind"] == "spoiled" for event in game.events)
        end = next((event["by"] for event in game.events if event["kind"] == "death"), end)
    won = game.status == "won"
    return {"bot": name, "won": won, "milestones": len(game.milestones), "steps": game.step_count,
            "spoiled": spoiled, "end": "" if won else end}  # fmt: skip


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    with multiprocessing.Pool() as pool:
        games = pool.map(play, [(name, FIRST + n) for n in range(count) for name in BOTS], chunksize=1)
    table = {}
    for name in BOTS:
        mine = [g for g in games if g["bot"] == name]
        reached = [sum(g["milestones"] > i for g in mine) for i in range(9)]
        table[name] = {
            "wins": reached[-1],
            "milestones": round(statistics.fmean(g["milestones"] for g in mine), 2),
            "reward": round(sum(reached[4:]) / (5 * count), 2),
            "reached": reached,
            "spoiled": round(statistics.fmean(g["spoiled"] for g in mine), 1),
            "steps": round(statistics.fmean(g["steps"] for g in mine)),
            "ends": dict(Counter(g["end"] for g in mine if g["end"]).most_common()),
        }
        print(name, table[name], flush=True)
    result = {"islands": [FIRST, FIRST + count - 1], "bots": table}
    if count == 200:
        (HERE / "results.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
