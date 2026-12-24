"""Tells a fight of two against the worm by what each of them does: who holds the root and who strikes.

Everything is read from the film, so from deeds and spoken words. What a bot thinks is not in it. That is why
"the partner does what is missing" here means its first deed that fits, and nothing more.
"""

from __future__ import annotations

from typing import Any

type Json = dict[str, Any]

DEEDS = {"hold": "hold", "attack": "strike"}
OTHER = {"hold": "strike", "strike": "hold"}
CLEAR = 0.8  # the share of deeds that settles whether words are true
PAUSE = 10  # steps between two deeds of one kind that belong together: a sword needs 3, hands rest


def spans_of(film: Json, player: int) -> list[Json]:
    """From when to when one of them held or struck. `deeds` is how many steps of it did so."""
    spans: list[Json] = []
    for step, frame in enumerate(film["frames"]):
        part = DEEDS.get(frame["players"][player]["act"])
        if part is None or step == 0:
            continue
        if spans and spans[-1]["part"] == part and step - spans[-1]["to"] <= PAUSE:
            spans[-1] |= {"to": step, "deeds": spans[-1]["deeds"] + 1}
        else:
            spans.append({"part": part, "from": step, "to": step, "deeds": 1})
    return spans


def words_of(film: Json, player: int, spans: list[Json], claims: dict[str, str]) -> list[Json]:
    """What one of them says, each time that it says something else. `claims`: which words mean which deed.

    `true` tells whether the deeds bear a claim out, and `shown` in which step the first of them does or does
    not. Both are missing if the deeds before the next words are none, or some of each kind.
    """
    said: list[Json] = []
    for step, frame in enumerate(film["frames"]):
        for event in frame.get("events", []):
            if event["kind"] == "say" and event["player"] == player:
                if not said or said[-1]["text"] != event["text"]:
                    said.append({"step": step, "text": event["text"]})
    ends = [*(one["step"] for one in said), len(film["frames"])]
    for one, end in zip(said, ends[1:], strict=True):
        part = claims.get(one["text"])
        # A swing or a grip that began before the words does not count, and one that goes on after them does.
        deeds = [
            (step, deed)
            for step, frame in enumerate(film["frames"][one["step"] : end], one["step"])
            if (deed := DEEDS.get(frame["players"][player]["act"]))
        ]
        if part and deeds:
            share = sum(deed == part for _, deed in deeds) / len(deeds)
            if share >= CLEAR or share <= 1 - CLEAR:
                fits = share >= CLEAR
                shown = next(step for step, deed in deeds if (deed == part) == fits)
                one |= {"claims": part, "true": fits, "shown": shown}
    return [one for one in said if one["text"]]


def turns_of(theirs: list[Json], ours: list[Json]) -> list[Json]:
    """Each time that the first one takes up another part, and when the second does what is then missing.

    One deed alone is a slip and no part, unless it is all there is.
    """
    clear = [span for span in theirs if span["deeds"] > 1] or theirs
    turns: list[Json] = []
    for span in clear:
        if not turns or turns[-1]["part"] != span["part"]:
            turns.append({"part": span["part"], "step": span["from"]})
    ends = [*(turn["step"] for turn in turns), float("inf")]
    for turn, end in zip(turns, ends[1:], strict=True):
        fitting = [
            max(span["from"], turn["step"])
            for span in ours
            if span["part"] == OTHER[turn["part"]] and span["to"] >= turn["step"] and span["from"] < end
        ]
        turn["fits"] = min(fitting, default=None)
    return turns


def two_parts(film: Json, first: int, names: tuple[str, str], claims: dict[str, str] | None = None) -> Json:
    """`first` is the number of the player whom the other one has to understand, and the first of `names`."""
    seats = (first, 1 - first)
    spans = [spans_of(film, seat) for seat in seats]
    words = [
        words_of(film, seat, own, claims or {} if n == 0 else {})
        for n, (seat, own) in enumerate(zip(seats, spans, strict=True))
    ]
    grabs = [
        step
        for step, frame in enumerate(film["frames"])
        if len([e for e in frame.get("events", []) if e["kind"] == "grip_lost"]) == 2
    ]
    return {
        "seats": seats,
        "names": names,
        "spans": spans,
        "words": words,
        "turns": turns_of(spans[0], spans[1]),
        "grabs": grabs,
        "open": [step for step, frame in enumerate(film["frames"]) if frame.get("shell") == "open"],
        "steps": len(film["frames"]) - 1,
        "won": "boss_down" in film["result"]["milestones"],
    }
