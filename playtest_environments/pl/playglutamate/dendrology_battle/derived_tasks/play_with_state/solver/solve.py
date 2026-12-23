"""Plays both tasks' battle with one simple plan and writes the winning presses to their `solution/` folders.

Run it again whenever the ROM changes: `uv run python <this file>`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = [HERE.parents[1] / name / "task" for name in ("play_with_state", "play_from_images")]
sys.path[:0] = [str(HERE.parents[6]), str(HERE.parents[2] / "environment"), str(TASKS[0] / "shared")]

from one_battle import OneBattle  # noqa: E402

from interfaces import Status  # noqa: E402
from interfaces.serialization import JsonObject  # noqa: E402

# Column and row of each move in its menu.
PLACES = {"Scrape": (0, 0), "Pine Needle": (0, 1), "Pinecone": (1, 0), "Pine Sap": (1, 1)}


def choose(view: JsonObject) -> str:
    """Root against a big hit, save sap while the foe roots, and otherwise hit as hard as it allows."""
    kind, pine = view["ginkgo"]["announces"]["kind"], view["pine"]
    if kind == "BIG HIT" and pine["root_ready"]:
        return "ROOT"
    if kind == "ROOT" or pine["sap"] == 0:
        return "Scrape"
    return "Pinecone" if pine["sap"] >= 2 else "Pine Needle"


def play_turn(battle: OneBattle) -> list[str]:
    """Chooses one move. Returns the buttons that did it."""
    start = len(battle.log)

    def cursor() -> str:
        return str(battle.game.view()["menu"]["cursor"])

    choice = choose(battle.game.view())
    command = "ROOT" if choice == "ROOT" else "MOVE"
    if cursor() != command:
        battle.press(["left" if command == "ROOT" else "right"])
    battle.press(["a"])
    if command == "MOVE":
        (column, row), (to_column, to_row) = PLACES[cursor()], PLACES[choice]
        if column != to_column:
            battle.press(["right" if to_column else "left"])
        if row != to_row:
            battle.press(["down" if to_row else "up"])
        if cursor() != choice:
            raise RuntimeError(f"the cursor is on {cursor()}, not {choice}")
        battle.press(["a"])
    return battle.log[start:]


def main() -> None:
    battle = OneBattle()
    calls: list[JsonObject] = []
    while not battle.over:
        calls.append({"tool": "press", "arguments": {"buttons": play_turn(battle)}})
    if battle.game.status() is not Status.WON:
        raise SystemExit("this plan loses, so nothing was written")
    for task in TASKS:
        text = "[\n" + ",\n".join(f"  {json.dumps(call)}" for call in calls) + "\n]\n"
        (task / "solution" / "actions.json").write_text(text, encoding="utf-8")
    print(f"won in {len(calls)} turns and {len(battle.log)} presses")


if __name__ == "__main__":
    main()
