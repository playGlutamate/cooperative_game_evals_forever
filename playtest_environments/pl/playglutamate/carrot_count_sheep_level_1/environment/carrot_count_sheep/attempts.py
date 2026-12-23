"""What the page compares you with after a win: the shortest solution and the posted model attempts."""

import json
from pathlib import Path

from carrot_count_sheep.env import ROOT
from interfaces.rollout import Replay
from interfaces.serialization import JsonObject

SHORTEST_WIN = 21
ROLLOUTS = ROOT.parent / "derived_tasks" / "basic_play_test" / "rollouts"


def winning_try(replay: Replay) -> JsonObject:
    """Moves since the last restart, which is what the page counts for you, and how many tries it took."""
    names = [step.action.name for step in replay.steps]
    tries = names.count("restart") + 1
    moves = names[::-1].index("restart") if tries > 1 else len(names)
    return {"moves": moves, "tries": tries}


def comparison(rollouts: Path = ROLLOUTS) -> JsonObject:
    """Each model's best win, with every state to watch and its playtest note.

    A copy of the game without the posted attempts has none, and that is fine.
    """
    best: dict[str, JsonObject] = {}
    for file in sorted(rollouts.glob("*/*/rollout.json")):
        record = json.loads(file.read_text(encoding="utf-8"))
        replay_file = file.with_name("replay.json")
        if not record["verdict"]["passed"] or not replay_file.is_file():
            continue
        replay = Replay.from_json(json.loads(replay_file.read_text(encoding="utf-8")))
        entry = {
            "model": record["model"],
            **winning_try(replay),
            "note": "\n\n".join(record["final_messages"]),
            "states": [replay.initial_state, *(step.state for step in replay.steps)],
        }
        if entry["model"] not in best or entry["moves"] < best[entry["model"]]["moves"]:
            best[entry["model"]] = entry
    return {"shortest": SHORTEST_WIN, "models": sorted(best.values(), key=lambda entry: entry["moves"])}
