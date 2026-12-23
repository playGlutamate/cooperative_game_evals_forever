"""Plays every submitted line with the game's own engine and compares it with the best that there is.

`best.json` holds the bark that an exhaustive search keeps in each fight. The tests search again to
confirm it.
"""

from __future__ import annotations

import json
from pathlib import Path

from wickerwood.cards import CARDS, FOES, SEASONS
from wickerwood.engine import Fight, FoeState, Game, Option

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject

HERE = Path(__file__).resolve().parent
SUBMISSION = Path("/submission/lines.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 100_000
LONGEST_LINE, LONGEST_PLAY = 200, 60
# What a fight is worth when it is won, but with less bark than possible.
WON = 0.5
KEY = {card.name: key for key, card in CARDS.items()}
KIND = {foe.name: kind for kind, foe in FOES.items()}


class BadLine(ValueError):
    """What is wrong with a line, in words."""


def set_up(fight: JsonObject) -> Game:
    game = Game(0)
    game.floor, game.phase = 1, "fight"
    game.bark, game.max_bark = fight["bark"], fight["most_bark"]
    foes: list[FoeState] = []
    for foe in fight["foes"]:
        kind = KIND[foe["name"]]
        plan = [[list(effect) for effect in move] for move in FOES[kind].plan]
        step = next(n for n in range(len(plan)) if plan[n:] + plan[:n] == foe["plan"])
        foes.append(FoeState(kind, foe["bark"], foe["bark"], step))
    # The top of the pile is its end, and starting a turn moves the wheel on by one.
    draw = [KEY[name] for name in reversed(fight["cards"])]
    game.fight = Fight("fight", foes, draw, season=(SEASONS.index(fight["season"]) - 1) % len(SEASONS))
    game._start_turn()
    return game


def read(game: Game, fight: JsonObject, play: object) -> Option:
    """`end`, `Bark Up` or `Twig Jab > Fog Weasel`, as one of the game's own options."""
    assert game.fight is not None
    if not isinstance(play, str):
        raise BadLine("is not text")
    if play.strip() == "end":
        return ("end",)
    name, aimed, target = (part.strip() for part in play.partition(">"))
    key = KEY.get(name)
    if key not in game.fight.hand:
        raise BadLine(f"plays {name[:40]!r}, which is not in the hand")
    foe = -1
    if CARDS[key].aimed:
        names = [f["name"] for f in fight["foes"]]
        if target not in names:
            raise BadLine(f"plays {name!r} without naming a foe of this fight")
        foe = names.index(target)
        if game.fight.foes[foe].bark <= 0:
            raise BadLine(f"aims at {target}, who has fallen")
    elif aimed:
        raise BadLine(f"aims {name!r}, which is not aimed at anyone")
    if CARDS[key].cost > game.fight.sap:
        raise BadLine(f"plays {name!r} without enough sap")
    return ("play", game.fight.hand.index(key), foe)


def bark_kept(fight: JsonObject, line: object) -> int:
    """The bark at the end of a fight won in time. Raises BadLine for any other line."""
    if line is None:
        raise BadLine("no line")
    if not isinstance(line, list) or len(line) > LONGEST_LINE:
        raise BadLine("the line is not a list of plays")
    game = set_up(fight)
    # What comes after the play that wins is not looked at, as the prompt says.
    for number, play in enumerate(line, 1):
        try:
            option = read(game, fight, play)
        except BadLine as error:
            raise BadLine(f"play {number} {error}") from None
        game.pick(option)
        if game.phase == "lost":
            raise BadLine(f"you fall at play {number}")
        if game.fight is None:
            return game.bark
        if game.fight.turn > fight["turns"]:
            raise BadLine(f"the foes still stand after turn {fight['turns']}")
    raise BadLine("the line stops before the fight is won")


def read_lines(path: Path) -> JsonObject:
    """No readable file means no lines."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        return {}
    try:
        lines = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        return {}
    return lines if isinstance(lines, dict) else {}


def shown(lines: JsonObject, fights: list[JsonObject]) -> str:
    """The lines as they were read, for the page that shows an attempt. Only what can be a line is kept."""
    kept = {
        fight["id"]: line
        for fight in fights
        if isinstance(line := lines.get(fight["id"]), list)
        and len(line) <= LONGEST_LINE
        and all(isinstance(play, str) and len(play) <= LONGEST_PLAY for play in line)
    }
    # ASCII only, so that no broken letter can stop it.
    return json.dumps(kept)


def grade(path: Path, fights: list[JsonObject], best: dict[str, int]) -> Verdict:
    lines = read_lines(path)
    checks: list[Check] = []
    total = 0.0
    won = 0
    for fight in fights:
        name, most = f"fight {fight['id']}", best[fight["id"]]
        try:
            kept = bark_kept(fight, lines.get(fight["id"]))
        except BadLine as error:
            checks.append(Check(name, passed=False, detail=str(error)))
            continue
        won += 1
        total += 1 if kept >= most else WON
        detail = f"won with {kept} bark" + (", the most possible" if kept >= most else ", more is possible")
        checks.append(Check(name, kept >= most, detail))
    right = sum(check.passed for check in checks)
    return Verdict(
        passed=right == len(fights),
        reward=round(total / len(fights), 3),
        summary=f"{right} of {len(fights)} fights played in the best way, {won} won",
        checks=tuple(checks),
        metrics={"best": right, "won": won, "fights": len(fights)},
    )


def main() -> None:
    fights = json.loads((HERE / "fights.json").read_text(encoding="utf-8"))["fights"]
    best = json.loads((HERE / "best.json").read_text(encoding="utf-8"))
    verdict = grade(SUBMISSION, fights, best)
    (OUTPUT / "shown").mkdir()
    (OUTPUT / "shown" / "lines.json").write_text(shown(read_lines(SUBMISSION), fights), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
