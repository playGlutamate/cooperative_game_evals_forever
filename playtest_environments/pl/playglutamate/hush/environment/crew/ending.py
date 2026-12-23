"""How a dive ended, read from its log: what to tell the crew, and what gave them away."""

from __future__ import annotations

from collections.abc import Sequence

from hush.engine import AIR, HULL, distance, distances
from hush.env import dive_from_json

from interfaces.serialization import JsonObject

NAMES = {"engine": "your engine", "winch": "the winch", "ping": "your ping", "bump": "the bump into rock"}
LURES = {"decoy": "your decoy", "vent": "a vent"}


def followed(states: Sequence[JsonObject], last: int) -> tuple[int, JsonObject] | None:
    """The round and the sound that the beast was after in round `last`, by the engine's own rule.

    `states[n]` is the cave after round n. The beast goes for the loudest sound where it is, and of equal ones
    for the newest. When it hears nothing new, it goes on to the last one.
    """
    for number in range(last, 0, -1):
        before, after = states[number - 1], states[number]
        if before["stunned"]:
            return None
        beast = tuple(before["beast"])
        heard = [
            (sound["loudness"] - distance(tuple(sound["at"]), beast), order, sound)
            for order, sound in enumerate(after["sounds"])
        ]
        if near := [entry for entry in heard if entry[0] >= 0]:
            return number, max(near, key=lambda entry: entry[:2])[2]
        if before["mood"] != "hunting":
            return None
    return None


def gave_away(states: Sequence[JsonObject]) -> str:
    """One line on the bite that sank the submarine."""
    last = len(states) - 1
    before, after = states[-2], states[-1]
    if after["sub"] == before["beast"]:
        if before["sub"] == before["beast"]:
            return "The beast had finished chewing, and you were still beside it."
        return "You steered right into it."
    found = followed(states, last)
    if found is None:
        return "It was on its way home, and you were in its way."
    number, sound = found
    when = "in the last round" if number == last else f"in round {number}"
    if sound["source"] in LURES:
        return f"It was after {LURES[sound['source']]} that rang {when}, and you were in its way."
    away = distance(tuple(sound["at"]), tuple(states[number - 1]["beast"]))
    steps = "1 step" if away == 1 else f"{away} steps"
    return (
        f"What gave you away: {NAMES[sound['source']]} {when}, {sound['loudness']} loud. It was {steps} off."
    )


def ending(states: Sequence[JsonObject]) -> JsonObject:
    """`text` says how close it was, which makes somebody dive again. `why` is for a dive that was lost."""
    last, rounds = states[-1], len(states) - 1
    aboard = len(last["all_divers"])
    if last["outcome"] == "won":
        bites = HULL - last["hull"]
        return {"text": f"{rounds} rounds, {['not one bite', 'one bite'][bites]}", "why": ""}
    if last["divers"]:
        text = f"{last['rescued']} of {aboard} divers aboard after {rounds} rounds."
    else:
        level, _ = dive_from_json(last)
        steps = distances(level, level.exit)[tuple(last["sub"])]
        text = f"All {aboard} divers aboard, {steps} step{'' if steps == 1 else 's'} from the way out."
    if last["outcome"] == "sunk":
        return {"text": text, "why": gave_away(states)}
    still = sum(len(state["sub_path"]) == 1 for state in states[1:])
    return {"text": text, "why": f"You lay still in {still} of {AIR} rounds." if still else ""}
