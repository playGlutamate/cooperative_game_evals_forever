"""Plays the recorded run again from the start, with every limit on cards and words."""

from __future__ import annotations

import json
from pathlib import Path

from two_walkers_rules import FIGHTS, KEEPER, LOOKOUT, NIGHT, TALK, Team

from interfaces import Check, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
FOES = sum(map(len, FIGHTS))


def replay(log: object) -> Team:
    """Raises ValueError for anything that the session could not have written."""
    if not isinstance(log, list) or len(log) > 3 * NIGHT:
        raise ValueError(f"the record is not a list of at most {3 * NIGHT} turns")
    team = Team()
    for number, entry in enumerate(log, 1):
        if team.status != "playing":
            raise ValueError("the record goes on after the end")
        if not isinstance(entry, dict) or not isinstance(entry.get("message"), str):
            raise ValueError(f"turn {number} is not a turn")
        message = entry["message"]
        if problem := team.why_not_say(message):
            raise ValueError(f"turn {number}: {problem}")
        if team.stage == "speak":
            if "plays" in entry:
                raise ValueError(f"turn {number} plays before the Lookout has spoken")
            team.speak(message)
            continue
        if team.stage == "lookout" and message:
            raise ValueError(f"turn {number} speaks out of turn")
        plays = entry.get("plays")
        if not isinstance(plays, list) or not all(
            isinstance(p, list) and len(p) == 2 and all(type(n) is int for n in p) for p in plays
        ):
            raise ValueError(f"turn {number} has no plays")
        cards = [(card, foe) for card, foe in plays]
        if problem := team.why_not_play(cards):
            raise ValueError(f"turn {number}: {problem}")
        team.play(cards, message)
    return team


def grade(path: Path) -> Verdict:
    try:
        team = replay(json.loads(path.read_bytes())["log"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        return Verdict(passed=False, reward=0.0, summary=f"there is no valid record: {error}")
    felled = sum(map(len, FIGHTS[: team.fight]))
    if team.fight < len(FIGHTS):
        felled += sum(foe.bark == 0 for foe in team.foes)
    won = team.status == "won"
    end = {"won": "won", "lost": "lost", "playing": "stopped before the end"}[team.status]
    said = [TALK - left for left in team.left]
    return Verdict(
        passed=won,
        reward=round(felled / FOES, 3),
        summary=f"{end}: {team.fight} of {len(FIGHTS)} fights won, {felled} of {FOES} foes felled",
        checks=tuple(
            Check(f"fight {n}: {' and '.join(fight)}", team.fight >= n) for n, fight in enumerate(FIGHTS, 1)
        ),
        metrics={
            "fights_won": team.fight,
            "foes_felled": felled,
            "rounds": team.round,
            "bark_left": team.bark,
            "characters_said_by_lookout": said[LOOKOUT],
            "characters_said_by_keeper": said[KEEPER],
        },
    )


def main() -> None:
    (OUTPUT / "verdict.json").write_text(canonical_json(grade(SUBMISSION).to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
