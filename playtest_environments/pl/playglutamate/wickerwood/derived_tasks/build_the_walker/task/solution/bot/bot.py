"""The reference walker. It carries a copy of the game's rules, to see where a turn would lead.

In a fight it plays each turn out in several imagined futures. Between fights it goes by numbers: what each
card, charm and place is worth. All numbers, in `params.json`, were trained on woods of their own.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from wickerwood.cards import CHARMS, SEASONS
from wickerwood.engine import FLOORS, Fight, FoeState, Game, Option

type Numbers = dict[str, float]

PARAMS: Numbers = json.loads(Path(__file__).with_name("params.json").read_text(encoding="utf-8"))
BEAM, FUTURES = 40, 6


# --- from what is seen back to a game that can be played on ---


def rebuild(seen: dict[str, Any]) -> Game:
    game = Game(0)
    for name in ("phase", "floor", "place", "bark", "max_bark", "acorns", "map", "picks"):
        setattr(game, name, seen[name])
    game.bundle, game.charms = list(seen["bundle"]), list(seen["charms"])
    game.offer = [o[1] for o in seen["options"] if o[0] in ("take", "buy")]
    if seen["fight"] is not None:
        saved = dict(seen["fight"])
        saved["season"] = SEASONS.index(saved["season"])
        saved["foes"] = [FoeState(**foe) for foe in saved["foes"]]
        game.fight = Fight(**saved)
    return game


# --- one turn of a fight ---


def danger(game: Game) -> float:
    """What the foes will do after this turn, before guard."""
    fight = game.fight
    if fight is None:
        return 0
    total = 0
    for foe in fight.foes:
        if foe.bark > 0:
            for effect in foe.move():
                if effect[0] == "hit":
                    total += game.blow(foe, effect[1]) * (effect[2] if len(effect) == 3 else 1)
    return total


def value(game: Game, p: Numbers) -> float:
    """How good things look at the start of a turn, or once a fight is over."""
    if game.phase == "lost":
        return -1000
    fight = game.fight
    if fight is None:
        return 500 + p["bark"] * game.bark
    foes = 0.0
    for foe in fight.foes:
        if foe.bark > 0:
            burrs = foe.burrs * (foe.burrs + 1) / 2
            foes += p["foe"] + max(1, foe.bark - p["burrs"] * burrs) + p["foe_vigour"] * foe.vigour
            foes -= p["brittle"] * foe.brittle + p["chill"] * foe.chill
    own = p["bark"] * game.bark + p["vigour"] * fight.vigour + p["roots"] * fight.roots
    own -= p["damp"] * fight.damp + p["cracked"] * fight.cracked + p["mud"] * fight.spent.count("mud")
    return own - p["foes"] * foes - (p["fear"] * danger(game) if game.bark < p["low"] else 0)


def line_key(game: Game) -> tuple[object, ...]:
    f = game.fight
    if f is None:
        return (game.phase, game.bark)
    foes = tuple((foe.bark, foe.guard, foe.burrs, foe.brittle, foe.chill) for foe in f.foes)
    return (tuple(sorted(f.hand)), f.sap, f.guard, f.vigour, f.roots, f.thorns, f.season, game.bark, foes)


def best_turn(game: Game, beam: int, p: Numbers) -> tuple[float, Option]:
    """The best way to play this turn in one imagined future, and what it starts with."""
    best: tuple[float, Option] = (-1e9, ("end",))
    lines: list[tuple[Game, Option | None]] = [(game, None)]
    seen: set[tuple[object, ...]] = set()
    turn = game.fight.turn if game.fight else 0
    while lines:
        grown: list[tuple[float, Game, Option]] = []
        for position, first in lines:
            for option in position.options():
                after = position.copy()
                after.pick(option)
                start = first or option
                if after.fight is None or after.fight.turn != turn:
                    worth = value(after, p)
                    if worth > best[0]:
                        best = (worth, start)
                    continue
                key = line_key(after)
                if key not in seen:
                    seen.add(key)
                    shield = min(after.fight.guard, danger(after))
                    grown.append(
                        (value(after, p) + p["shield"] * shield + p["sap"] * after.fight.sap, after, start)
                    )
        grown.sort(key=lambda line: -line[0])
        lines = [(position, start) for _, position, start in grown[:beam]]
    return best


# --- between fights ---


def way_ahead(game: Game, floor: int, place: int, p: Numbers, depth: int = 5) -> float:
    """What the next floors are worth to a walker with this much bark."""
    if floor > len(game.map) or not depth:
        return 0
    here = game.map[floor - 1][place]
    health = game.bark / game.max_bark
    match here["kind"]:
        case "fight":
            worth = p["way_fight"]
        case "elite":
            worth = p["way_elite"] * (health - p["way_elite_health"])
        case "rest":
            worth = p["way_rest"] - p["way_rest_health"] * health
        case "market":
            worth = p["way_market"] + p["way_acorns"] * game.acorns / 100
        case _:
            worth = 0.0
    onward = max((way_ahead(game, floor + 1, n, p, depth - 1) for n in here["to"]), default=0.0)
    return float(worth) + 0.8 * onward


def taste(game: Game, key: str, p: Numbers) -> float:
    """What one more of this card, or this charm, is worth. A second and a third are worth less."""
    if key in CHARMS:
        return p[f"charm_{key}"]
    plain = key.rstrip("+")
    have = sum(card.rstrip("+") == plain for card in game.bundle)
    return p.get(plain, 0.0) + (p["grafted"] if key.endswith("+") else 0) - p["again"] * have


def choose(game: Game, options: list[Option], p: Numbers) -> Option:
    match game.phase:
        case "map":
            return max(options, key=lambda o: way_ahead(game, game.floor + 1, int(o[1]), p))
        case "reward":
            enough = p["enough"] + p["enough_more"] * (len(game.bundle) - 14)
            wanted = [o for o in options if o[0] == "take"]
            best = max(wanted, key=lambda o: taste(game, str(o[1]), p))
            return best if best[1] in CHARMS or taste(game, str(best[1]), p) >= enough else ("skip",)
        case "rest":
            hurt = game.bark < game.max_bark * p["heal_last" if game.floor == FLOORS - 1 else "heal"]
            return ("heal",) if hurt or ("choose_graft",) not in options else ("choose_graft",)
        case "graft":
            return max(options, key=lambda o: p.get(f"graft_{o[1]}", p.get(str(o[1]), 0.0)))
        case "market":
            wanted = [o for o in options if o[0] == "buy" and taste(game, str(o[1]), p) >= p["buy"]]
            if wanted:
                return max(wanted, key=lambda o: taste(game, str(o[1]), p))
            return ("choose_prune",) if ("choose_prune",) in options else ("leave",)
        case "prune":
            for key in ("twig_jab", "bark_up") if p["prune_jab"] > 0 else ("bark_up", "twig_jab"):
                if ("prune", key) in options:
                    return ("prune", key)
    return options[0]


class Bot:
    def __init__(self, params: Numbers | None = None) -> None:
        self.p = params or PARAMS
        self.rng = random.Random(0)

    def act(self, seen: dict[str, Any]) -> int:
        game = rebuild(seen)
        options = game.options()
        if len(options) == 1:
            return 1
        chosen = choose(game, options, self.p) if game.fight is None else self.fight(game, options)
        return options.index(chosen) + 1

    def fight(self, game: Game, options: list[Option]) -> Option:
        """The start that is best in most imagined futures, and between equals the one that promised more."""
        votes: dict[Option, float] = {}
        for _ in range(FUTURES):
            worth, option = best_turn(game.imagine(self.rng.getrandbits(63)), BEAM, self.p)
            votes[option] = votes.get(option, 0) + 1 + worth / 1e6
        return max(options, key=lambda o: votes.get(o, -1.0))
