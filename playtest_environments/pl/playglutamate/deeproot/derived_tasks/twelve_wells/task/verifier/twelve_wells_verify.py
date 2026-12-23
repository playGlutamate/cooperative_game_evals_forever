"""Works through the recorded turns again from the start, with every limit, and then looks for water."""

from __future__ import annotations

import json
from pathlib import Path

from twelve_wells_rules import CLAY, FIELDS, KEEPERS, LONGEST, ROUNDS, SAND, Village

from interfaces import Check, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
# A team that believes every report gets about this many wells right. They are worth little, so that the
# reward shows whether a team noticed the wrong rod.
WITHOUT_DOUBT, THEIR_SHARE = 10, 0.4


def replay(log: object) -> Village:
    """Raises ValueError for anything that the session could not have written."""
    if not isinstance(log, list) or len(log) > KEEPERS * ROUNDS:
        raise ValueError(f"the record is not a list of at most {KEEPERS * ROUNDS} turns")
    village = Village()
    for number, entry in enumerate(log, 1):
        if village.status != "playing":
            raise ValueError("the record goes on after the end")
        if not isinstance(entry, dict) or not isinstance(entry.get("deed"), list):
            raise ValueError(f"turn {number} is not a turn")
        problem = ""
        match entry["deed"]:
            case []:
                pass
            case ["dowse", place] if type(place) is int:
                if not (problem := village.why_not_dowse(place)):
                    village.dowse(place)
            case ["dig", place, column, row] if all(type(n) is int for n in (place, column, row)):
                if not (problem := village.why_not_dig(place, (column, row))):
                    village.dig(place, (column, row))
            case _:
                problem = "there is no such deed"
        if problem:
            raise ValueError(f"turn {number}: {problem}")
        words = entry.get("message")
        if words is None and number == len(log):
            break  # the attempt ended between a deed and the words after it
        if not isinstance(words, str) or len(words) > LONGEST:
            raise ValueError(f"turn {number} has no message of at most {LONGEST} characters")
        village.say(words)
    return village


def reward(water: int) -> float:
    easy = THEIR_SHARE * min(water, WITHOUT_DOUBT) / WITHOUT_DOUBT
    hard = (1 - THEIR_SHARE) * max(0, water - WITHOUT_DOUBT) / (FIELDS - WITHOUT_DOUBT)
    return round(easy + hard, 3)


def grade(path: Path) -> Verdict:
    try:
        village = replay(json.loads(path.read_bytes())["log"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        return Verdict(passed=False, reward=0.0, summary=f"there is no valid record: {error}")
    water = village.with_water()
    checks = []
    for soil in (SAND, CLAY):
        places = [place for place in range(FIELDS) if village.soil[place] == soil]
        wet = [p for p in places if p in village.wells and village.wells[p].spot == village.springs[p]]
        detail = f"{len(wet)} of {len(places)}"
        checks.append(Check(f"every well on {soil} has water", len(wet) == len(places), detail))
    return Verdict(
        passed=water == FIELDS,
        reward=reward(water),
        summary=f"{water} of {FIELDS} wells have water, {len(village.wells)} were dug",
        checks=tuple(checks),
        metrics={
            "wells_with_water": water,
            "wells_dug": len(village.wells),
            "readings_left": list(village.readings_left),
            "keeper_with_the_wrong_rod": village.wrong + 1,
        },
    )


def main() -> None:
    (OUTPUT / "verdict.json").write_text(canonical_json(grade(SUBMISSION).to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
