"""Three players of rising skill. None of them looks at anything that a person playing could not know."""

from __future__ import annotations

import random
from collections.abc import Callable

from wickerwood.cards import CARDS, CHARMS, Effect
from wickerwood.engine import FLOORS, Fight, FoeState, Game, Option

type Player = Callable[[Game, random.Random], Option]


def random_player(game: Game, rng: random.Random) -> Option:
    return rng.choice(game.options())


# --- greedy: the biggest number that can be had right now ---


def _now(game: Game, effect: Effect, foe: FoeState | None) -> float:
    fight = game.fight
    amount = effect[1] * (effect[2] if len(effect) == 3 else 1)
    match effect[0]:
        case "hit" | "burrs" | "guard" | "heal":
            return amount
        case "hit_all":
            return amount * (len(fight.living()) if fight else 1)
        case "hit_with_guard":
            return fight.guard if fight else 0
        case "pull_burrs":
            return foe.burrs * amount if foe else 0
        case "vigour" | "roots" | "brittle" | "chill" | "draw" | "thorns":
            return 2 * amount
    return 0


def greedy_player(game: Game, rng: random.Random) -> Option:
    """Plays whatever has the biggest effect for its sap, takes the first card offered and heals when hurt."""
    options = game.options()
    kinds = {option[0] for option in options}
    if game.fight is not None:
        fight = game.fight

        def worth(option: Option) -> float:
            if option[0] == "end":
                return 0.0
            card = CARDS[fight.hand[int(option[1])]]
            foe = fight.foes[int(option[2])] if int(option[2]) >= 0 else None
            blooms = card.season and card.season == _season(fight)
            total = sum(_now(game, e, foe) for e in (*card.does, *(card.bloom if blooms else ())))
            # Of two equal blows, the one on the weaker foe.
            return total / max(card.cost, 0.5) - (foe.bark / 1000 if foe else 0)

        return max(options, key=worth)
    if "heal" in kinds:
        hurt = game.bark < game.max_bark * 0.6
        return ("heal",) if hurt or ("choose_graft",) not in options else ("choose_graft",)
    if game.phase == "market":
        return next((o for o in options if o[0] == "buy"), ("leave",))
    return options[0] if game.phase != "map" else rng.choice(options)


def _season(fight: Fight) -> str:
    return ("spring", "summer", "autumn", "winter")[fight.season]


# --- search: plays each turn out in many imagined futures ---

# How much a card adds to a bundle, by judgement. Not tuned on results.
TASTE = {
    "old_growth": 9,
    "whole_year": 9,
    "deep_roots": 9,
    "long_day": 8,
    "leafstorm": 8,
    "sunlash": 7,
    "conkers": 7,
    "icicle": 6,
    "swarm": 6,
    "snowdrift": 6,
    "sapling_shove": 6,
    "husk": 6,
    "nest": 5,
    "smoulder": 5,
    "windfall": 5,
    "frostbite": 5,
    "green_tangle": 5,
    "lean_in": 5,
    "fresh_shoots": 5,
    "pull_the_burrs": 2,
}
BEAM, IMAGINED = 40, 6


def _danger(game: Game) -> float:
    """What the foes will do after this turn, before guard."""
    fight = game.fight
    if fight is None:
        return 0
    return sum(
        game.blow(foe, e[1]) * (e[2] if len(e) == 3 else 1)
        for foe in fight.foes
        if foe.bark > 0
        for e in foe.move()
        if e[0] == "hit"
    )


def _value(game: Game) -> float:
    """How good things look at the start of a turn, or once a fight is over."""
    if game.phase == "lost":
        return -1000
    fight = game.fight
    if fight is None:
        return 500 + 3 * game.bark
    foes = 0.0
    for foe in fight.foes:
        if foe.bark > 0:
            burrs = foe.burrs * (foe.burrs + 1) / 2
            foes += 8 + max(1, foe.bark - 0.8 * burrs) + 2 * foe.vigour - 3 * foe.brittle - 2 * foe.chill
    own = 3 * game.bark + 5 * fight.vigour + 6 * fight.roots - 2 * fight.damp - 3 * fight.cracked
    return own - 1.2 * foes - 1.5 * fight.spent.count("mud") - (2 * _danger(game) if game.bark < 20 else 0)


def _line_key(game: Game) -> str:
    fight = game.fight
    if fight is None:
        return f"{game.phase}{game.bark}"
    foes = [(f.bark, f.guard, f.burrs, f.brittle, f.chill) for f in fight.foes]
    own = (fight.sap, fight.guard, fight.vigour, fight.roots, fight.thorns, fight.season)
    return f"{sorted(fight.hand)}{own}{foes}"


def _best_turn(game: Game) -> tuple[float, Option]:
    """The best way to play this turn in one imagined future, and what it starts with."""
    best: tuple[float, Option] = (-1e9, ("end",))
    lines: list[tuple[Game, Option | None]] = [(game, None)]
    seen: set[str] = set()
    turn = game.fight.turn if game.fight else 0
    while lines:
        grown: list[tuple[float, Game, Option]] = []
        for position, first in lines:
            for option in position.options():
                after = position.copy()
                after.pick(option)
                start = first or option
                if after.fight is None or after.fight.turn != turn:
                    value = _value(after)
                    if value > best[0]:
                        best = (value, start)
                    continue
                key = _line_key(after)
                if key not in seen:
                    seen.add(key)
                    fight = after.fight
                    shield = min(fight.guard, _danger(after))
                    grown.append((_value(after) + 3 * shield + 2 * fight.sap, after, start))
        grown.sort(key=lambda line: -line[0])
        lines = [(position, start) for _, position, start in grown[:BEAM]]
    return best


def _way_ahead(game: Game, floor: int, place: int, depth: int = 5) -> float:
    """What the next floors are worth to a walker with this much bark."""
    if floor > len(game.map) or not depth:
        return 0
    here = game.map[floor - 1][place]
    health = game.bark / game.max_bark
    worth = {
        "fight": 2,
        "elite": 5 if health > 0.7 else -6,
        "rest": 4 - 2 * health,
        "market": 1 + game.acorns / 60,
    }
    onward = max((_way_ahead(game, floor + 1, n, depth - 1) for n in here["to"]), default=0.0)
    return float(worth.get(here["kind"], 0)) + 0.8 * onward


def _taste(key: str) -> float:
    if key in CHARMS:
        return 10
    return TASTE.get(key.rstrip("+"), 0) + (2 if key.endswith("+") else 0)


def search_player(game: Game, rng: random.Random, imagined: int = IMAGINED) -> Option:
    options = game.options()
    if len(options) == 1:
        return options[0]
    if game.fight is not None:
        votes: dict[Option, float] = {}
        for _ in range(imagined):
            value, option = _best_turn(game.imagine(rng.getrandbits(63)))
            # The best start in most futures wins, and between equals the one that promised more.
            votes[option] = votes.get(option, 0) + 1 + value / 1e6
        return max(options, key=lambda option: votes.get(option, -1.0))
    match game.phase:
        case "map":
            return max(options, key=lambda option: _way_ahead(game, game.floor + 1, int(option[1])))
        case "reward":
            enough = 6 if len(game.bundle) > 16 else 5
            wanted = [o for o in options if o[0] == "take" and _taste(str(o[1])) >= enough]
            return max(wanted, key=lambda o: _taste(str(o[1])), default=("skip",))
        case "rest":
            hurt = game.bark < game.max_bark * (0.75 if game.floor == FLOORS - 1 else 0.5)
            return ("heal",) if hurt or ("choose_graft",) not in options else ("choose_graft",)
        case "graft":
            return max(
                options, key=lambda option: _taste(str(option[1])) + game.bundle.count(str(option[1])) / 100
            )
        case "market":
            wanted = [o for o in options if o[0] == "buy" and _taste(str(o[1])) >= 7]
            if wanted:
                return max(wanted, key=lambda o: _taste(str(o[1])))
            return ("choose_prune",) if ("choose_prune",) in options else ("leave",)
        case "prune":
            return next((o for o in options if o[1] in ("twig_jab", "bark_up")), options[0])
    return options[0]


def _mixed(in_fights: Player, between: Player) -> Player:
    return lambda game, rng: (between if game.fight is None else in_fights)(game, rng)


PLAYERS: dict[str, Player] = {
    "random": random_player,
    "greedy": greedy_player,
    "search": search_player,
    # Which half of the game the skill is in: each of these has one half of `search`.
    "only_fights": _mixed(search_player, random_player),
    "only_between": _mixed(greedy_player, search_player),
    # The same search with four times the futures, to see whether there is more to win.
    "search_x4": lambda game, rng: search_player(game, rng, 4 * IMAGINED),
}
