"""An attempt at this task: the village, and beside it what each keeper read, heard, dug and said.

The turns are played again from the four transcripts with the rules of the task. They must end as the verdict
says.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / "environment" / "web"), str(HERE.parent / "task" / "shared")]

from answer_page import build, read  # noqa: E402
from twelve_wells_rules import KEEPERS, READINGS, ROUNDS, SIDE, WELLS, Village  # noqa: E402


def accepted(file: Path) -> list[tuple[str, dict]]:
    """The calls that did something. Refused ones changed nothing, and `look` never does."""
    entries = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    return [
        (entry["tool"], entry["arguments"])
        for entry in entries
        if entry["role"] == "tool" and entry["tool"] in ("dowse", "dig", "say") and not entry["is_error"]
    ]


def turns_of(calls: list[list[tuple[str, dict]]]) -> tuple[Village, list[dict]]:
    """Whoever has no calls left has stopped, and is passed over as in the session."""
    village, waiting, turns = Village(), [list(mine) for mine in calls], []
    while village.status == "playing" and any(waiting):
        keeper = village.turn_of
        turn = {"round": village.round, "keeper": keeper, "deed": None, "field": None, "spot": None}
        mine = waiting[keeper]
        if mine and mine[0][0] != "say":
            tool, given = mine.pop(0)
            place = given["field"] - 1
            spot = (given["column"], given["row"]) if tool == "dig" else None
            if problem := village.why_not_dig(place, spot) if spot else village.why_not_dowse(place):
                raise ValueError(f"round {village.round}, keeper {keeper + 1}: {problem}")
            if spot:
                village.dig(place, spot)
            else:
                spot = village.dowse(place)
            turn |= {"deed": tool, "field": place, "spot": spot}
        # The clock can run out between a deed and the words after it.
        turn["said"] = mine.pop(0)[1]["message"] if mine else ""
        village.say(turn["said"])
        turns.append(turn)
    return village, turns


def page_of(folder: Path, note: str) -> str:
    record = read(folder)
    calls = [accepted(folder / f"transcript_player_{n + 1}.jsonl") for n in range(KEEPERS)]
    village, turns = turns_of(calls)
    metrics = record["verdict"]["metrics"]
    if (village.with_water(), len(village.wells), village.readings_left) != (
        metrics["wells_with_water"], metrics["wells_dug"], metrics["readings_left"],
    ):  # fmt: skip
        raise ValueError("the transcripts do not lead to the result in the verdict")
    return build(
        record, note, HERE / "page.js", turns=turns, soil=village.soil, springs=village.springs,
        wrong=metrics["keeper_with_the_wrong_rod"] - 1,
        limits={"side": SIDE, "rounds": ROUNDS, "readings": READINGS, "wells": WELLS, "keepers": KEEPERS},
    )  # fmt: skip
