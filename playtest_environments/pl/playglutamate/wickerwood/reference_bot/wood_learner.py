"""A walker that starts out knowing nothing, and what it learns with. `train_walker.py` has the rounds.

By hand: it knows the rules, so it can play one turn out in its head, and `about_the_fight`, `about_the_walk`
and `about_the_place` say what it looks at. Nobody tells it what is good: not that a hit is better than none,
that dying is bad, or which card is strong. All its weights start at 0. After every round they are fitted, by
least squares, to one question: how far did the walks get that looked like this?
"""

from __future__ import annotations

import random
import sys
from collections import Counter
from dataclasses import dataclass, field
from operator import mul
from pathlib import Path
from typing import Any

ENVIRONMENT = Path(__file__).resolve().parents[1] / "environment"
if str(ENVIRONMENT) not in sys.path:
    sys.path.insert(0, str(ENVIRONMENT))

from wickerwood.cards import CARDS, CHARMS, FOES  # noqa: E402
from wickerwood.engine import FLOORS, Fight, FoeState, Game, Option  # noqa: E402

type Row = list[float]
type Table = list[Row]

# A walk is worth the floors it clears. The Feller's fall is worth ten more, and hurting him up to five.
VICTORY, HURT = 10, 5
FANCY, FANCIED = 0.4, 2.0  # how many of the walks love one card for no reason, and how much
BEAM = 4  # half-played turns that it follows at the same time

PLAIN = [key for key in CARDS if not key.endswith("+") and key != "mud"]
OFFERED = [key for key in PLAIN if CARDS[key].rarity != "starter"]
KINDS = ("fight", "elite", "rest", "market")


# --- what it looks at ---


def _might(kind: str) -> float:
    """How hard a foe hits in a turn, on average over its plan."""
    plan = FOES[kind].plan
    hits = [e[1] * (e[2] if len(e) == 3 else 1) for move in plan for e in move if e[0] == "hit"]
    return sum(hits) / len(plan)


MIGHT = {kind: _might(kind) for kind in FOES}
FIGHT = (
    "one", "bark", "bark up to 20", "foes", "their bark", "their bark and might", "burrs", "their vigour",
    "brittle", "chill", "vigour", "vigour in a long fight", "roots", "roots in a long fight", "damp",
    "cracked", "mud", "blows to come", "blows that would kill", "the Feller", "a hard fight", "night",
)  # fmt: skip
WALK = [f"floor {n}" for n in range(FLOORS + 1)]
WALK += ["bark", "bark up to 25", "bark near the end", "acorns", "most bark", "cards", "grafted cards"]
FIRST_CARD = len(WALK)
WALK += [*PLAIN, *(f"{key}+" for key in PLAIN), *CHARMS]
AT = {name: n for n, name in enumerate(WALK)}
PLACE = [f"{kind}: {what}" for kind in KINDS for what in ("always", "with much bark", "with acorns or late")]


def blows(game: Game, fight: Fight) -> int:
    """What the foes will do after this turn, before guard. Every player can see it."""
    total = 0
    for foe in fight.foes:
        if foe.bark > 0:
            for effect in foe.move():
                if effect[0] == "hit":
                    total += game.blow(foe, effect[1]) * (effect[2] if len(effect) == 3 else 1)
    return total


def about_the_fight(game: Game, fight: Fight, bark: float, coming: int) -> Row:
    living = whole = burnt = vigour = brittle = chill = 0
    might = 0.0
    for foe in fight.foes:
        if foe.bark > 0:
            burrs = foe.burrs * (foe.burrs + 1) / 2
            living += 1
            whole += foe.bark
            might += max(1, foe.bark - burrs) * (MIGHT[foe.kind] + foe.vigour)
            burnt += min(foe.bark, burrs)
            vigour += foe.vigour
            brittle += min(3, foe.brittle)
            chill += min(3, foe.chill)
    mud = fight.spent.count("mud") + fight.draw.count("mud")
    return [
        1.0, bark / 20, min(bark, 20) / 20, living, whole / 20, might / 200, burnt / 20, vigour / 3, brittle,
        chill, fight.vigour / 3, fight.vigour * whole / 200, fight.roots / 3, fight.roots * whole / 200,
        fight.damp, fight.cracked, mud, coming / 10, max(0, coming - bark) / 10, fight.kind == "boss",
        fight.kind == "elite", max(0, fight.turn - 8) / 3,
    ]  # fmt: skip


def about_the_walk(game: Game) -> Row:
    row, n, bark = [0.0] * len(WALK), FLOORS + 1, game.bark
    row[game.floor] = 1.0
    row[n : n + 6] = (
        bark / 20, min(bark, 25) / 20, bark / 20 if game.floor >= 18 else 0.0, game.acorns / 50,
        game.max_bark / 20, (len(game.bundle) - 10) / 5,
    )  # fmt: skip
    for key in game.bundle:
        if key[-1] == "+":
            row[n + 6] += 1
            row[AT[key]] += 1
            key = key[:-1]
        row[AT[key]] += 1
    for charm in game.charms:
        row[AT[charm]] = 1.0
    return row


def about_the_place(game: Game, kind: str) -> Row:
    row = [0.0] * len(PLACE)
    if kind in KINDS:
        n = 3 * KINDS.index(kind)
        other = game.acorns / 100 - 0.6 if kind == "market" else (game.floor - 10) / 10
        row[n : n + 3] = 1.0, game.bark / game.max_bark - 0.6, other
    return row


def dot(weights: Row, row: Row) -> float:
    return sum(map(mul, weights, row))


# --- how it chooses ---


@dataclass(slots=True)
class Mind:
    """All that is learned: what a fight, a walk and a place are worth, in floors, and how sure it is."""

    fight: Row = field(default_factory=lambda: [0.0] * len(FIGHT))
    walk: Row = field(default_factory=lambda: [0.0] * len(WALK))
    place: Row = field(default_factory=lambda: [0.0] * len(PLACE))
    unsure_walk: Row = field(default_factory=lambda: [1.0] * len(WALK))
    unsure_place: Row = field(default_factory=lambda: [1.0] * len(PLACE))

    def to_json(self) -> dict[str, Row]:
        return {name: [round(n, 6) for n in getattr(self, name)] for name in Mind.__slots__}

    def daring(self, luck: random.Random) -> Mind:
        """For one walk, what it is unsure of counts for a little more or less. So it tries things."""
        walk = [
            w + luck.gauss(0, u) if n > FLOORS + 5 else w
            for n, (w, u) in enumerate(zip(self.walk, self.unsure_walk, strict=True))
        ]
        if luck.random() < FANCY:  # or a card that did badly once would never get another chance
            walk[AT[luck.choice(OFFERED)]] += FANCIED
        place = [w + luck.gauss(0, u) for w, u in zip(self.place, self.unsure_place, strict=True)]
        return Mind(self.fight, walk, place, self.unsure_walk, self.unsure_place)


def copied(game: Game) -> Game:
    """`Game.copy`, three times as fast. A test holds them against each other."""
    other = object.__new__(Game)
    other.seed, other.rolls, other.phase, other.floor = game.seed, game.rolls, game.phase, game.floor
    other.place, other.bark, other.max_bark, other.acorns = game.place, game.bark, game.max_bark, game.acorns
    other.picks, other.map = game.picks, game.map
    other.bundle, other.charms, other.offer = game.bundle[:], game.charms[:], game.offer[:]
    f = game.fight
    other.fight = f and Fight(
        f.kind,
        [
            FoeState(o.kind, o.bark, o.max_bark, o.step, o.guard, o.vigour, o.burrs, o.brittle, o.chill)
            for o in f.foes
        ],
        f.draw[:], f.hand[:], f.spent[:], f.gone[:],
        f.turn, f.season, f.sap, f.guard, f.vigour, f.thorns, f.roots, f.damp, f.cracked,
    )  # fmt: skip
    return other


def _same(game: Game, fight: Fight) -> tuple[object, ...]:
    """Two orders of the same cards that end alike need to be thought through only once."""
    foes = tuple((o.bark, o.guard, o.burrs, o.brittle, o.chill) for o in fight.foes)
    own = (fight.sap, fight.guard, fight.vigour, fight.roots, fight.thorns, fight.season, game.bark)
    return (tuple(sorted(fight.hand)), own, foes)


def best_turn(game: Game, mind: Mind, before: float, luck: random.Random) -> Option:
    """Plays the turn out in one imagined future, in many orders, and gives the first pick of the best.

    `before` is what the walk was worth when the fight began: a fight is judged by what it changes.
    """
    best: tuple[float, Option] = (-1e9, ("end",))
    lines: list[tuple[Game, Option | None]] = [(game, None)]
    known: set[tuple[object, ...]] = set()
    turn = game.fight.turn if game.fight else 0
    while lines:
        grown: list[tuple[float, Game, Option]] = []
        for position, first in lines:
            for option in position.options():
                after = copied(position)
                after.pick(option)
                start, fight = first or option, after.fight
                if fight is None:
                    worth = _end_of(after, mind.walk) - before
                elif fight.turn != turn:
                    worth = dot(mind.fight, about_the_fight(after, fight, after.bark, blows(after, fight)))
                else:
                    same = _same(after, fight)
                    if same not in known:
                        known.add(same)
                        coming = blows(after, fight)
                        left = after.bark - max(0, coming - fight.guard)
                        worth = dot(mind.fight, about_the_fight(after, fight, left, coming))
                        grown.append((worth + 0.1 * min(left, 0) + luck.random() * 1e-6, after, start))
                    continue
                worth += luck.random() * 1e-6  # dice, as long as everything is worth the same
                if worth > best[0]:
                    best = (worth, start)
        grown.sort(key=lambda line: -line[0])
        lines = [(position, start) for _, position, start in grown[:BEAM]]
    return best[1]


def _end_of(game: Game, walk: Row) -> float:
    if game.phase == "won":
        return FLOORS + VICTORY + game.bark / 100
    return game.floor - 1 if game.phase == "lost" else dot(walk, about_the_walk(game))


def way_on(game: Game, floor: int, place: int, weights: Row, depth: int = 5) -> float:
    if floor > FLOORS or not depth:
        return 0.0
    here = game.map[floor - 1][place]
    onward = max((way_on(game, floor + 1, n, weights, depth - 1) for n in here["to"]), default=0.0)
    return dot(weights, about_the_place(game, here["kind"])) + 0.8 * onward


def between_fights(game: Game, options: list[Option], mind: Mind, luck: random.Random) -> Option:
    def worth(option: Option) -> float:
        if option[0] == "go":
            return way_on(game, game.floor + 1, int(option[1]), mind.place)
        after = copied(game)
        after.pick(option)
        if option[0] in ("choose_graft", "choose_prune"):  # as good as the best card to do it to
            changed = []
            for further in after.options():
                one = copied(after)
                one.pick(further)
                changed.append(dot(mind.walk, about_the_walk(one)))
            return max(changed)
        return dot(mind.walk, about_the_walk(after))

    return max(options, key=lambda option: worth(option) + luck.random() * 1e-6)


# --- what it learns from ---


def _grow(table: Table, row: Row, other: Row) -> None:
    """Adds the product of every pair. Most of a row is 0, which is skipped."""
    filled = [(n, value) for n, value in enumerate(other) if value]
    for n, value in enumerate(row):
        if value:
            line = table[n]
            for m, more in filled:
                line[m] += value * more


@dataclass(slots=True)
class Lessons:
    """Sums over many walks. They are all that a fit needs, so no walk has to be kept."""

    walks: Table = field(default_factory=lambda: [[0.0] * len(WALK) for _ in WALK])
    walks_far: Row = field(default_factory=lambda: [0.0] * len(WALK))
    places: Table = field(default_factory=lambda: [[0.0] * len(PLACE) for _ in PLACE])
    places_far: Row = field(default_factory=lambda: [0.0] * len(PLACE))
    places_walks: Table = field(default_factory=lambda: [[0.0] * len(WALK) for _ in PLACE])
    fights: Table = field(default_factory=lambda: [[0.0] * len(FIGHT) for _ in FIGHT])
    fights_far: Row = field(default_factory=lambda: [0.0] * len(FIGHT))
    fights_walks: Table = field(default_factory=lambda: [[0.0] * len(WALK) for _ in FIGHT])
    rows: float = 0.0
    squares: float = 0.0

    def add(self, other: Lessons, keep: float = 1.0) -> None:
        """`keep` is how much of the older lessons still counts."""
        for name in Lessons.__slots__:
            mine, theirs = getattr(self, name), getattr(other, name)
            if isinstance(mine, float):
                setattr(self, name, keep * mine + theirs)
            elif isinstance(mine[0], float):
                mine[:] = [keep * a + b for a, b in zip(mine, theirs, strict=True)]
            else:
                for one, two in zip(mine, theirs, strict=True):
                    one[:] = [keep * a + b for a, b in zip(one, two, strict=True)]

    def to_json(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in Lessons.__slots__}


@dataclass(slots=True)
class Walked:
    """One walk, as the page tells it."""

    lanes: str = ""  # the place on each floor, 0 to 2, and 1 where there is only one
    won: bool = False
    floors: int = 0
    by: str = ""  # who ended it
    # In how many fights each foe stood, and in how many of them it fell.
    met: Counter[str] = field(default_factory=Counter)
    felled: Counter[str] = field(default_factory=Counter)
    offered: Counter[str] = field(default_factory=Counter)
    taken: Counter[str] = field(default_factory=Counter)
    bundle: list[str] = field(default_factory=list)
    charms: list[str] = field(default_factory=list)
    picks: list[int] = field(default_factory=list)


def walk(seed: int, mind: Mind, lessons: Lessons | None = None) -> Walked:
    """One walk through the wood of a seed. With `lessons` it tries things out, and adds what came of them."""
    luck, game, told = random.Random(seed), Game(seed), Walked()
    if lessons is not None:
        mind = mind.daring(luck)
    walks: list[Row] = []
    places: list[tuple[Row, Row]] = []
    fights: list[tuple[list[Row], Row, Row | None, float]] = []
    turns: list[Row] = []
    before, start, feller, seen_turn = 0.0, [], 1.0, 0
    foes: list[str] = []
    while options := game.options():
        fight = game.fight
        if fight is None:
            chosen = options[0] if len(options) == 1 else between_fights(game, options, mind, luck)
            if game.phase == "map":
                floor = game.map[game.floor]
                told.lanes += str(chosen[1] if len(floor) > 1 else 1)
                if lessons is not None:
                    row = about_the_walk(game)
                    walks.append(row)
                    if len(options) > 1:
                        places.append((about_the_place(game, floor[int(chosen[1])]["kind"]), row))
            elif game.phase == "reward":
                told.offered.update(game.offer)
                if chosen[0] == "take":
                    told.taken[str(chosen[1])] += 1
            game.pick(chosen)
            if game.fight is not None:
                start = about_the_walk(game)
                start[game.floor], start[game.floor - 1] = 0.0, 1.0
                before, turns, seen_turn = dot(mind.walk, start), [], 0
                foes = list(dict.fromkeys(foe.kind for foe in game.fight.foes))
                told.met.update(foes)
        else:
            if fight.turn != seen_turn:
                seen_turn = fight.turn
                if fight.kind == "boss":
                    feller = fight.foes[0].bark / fight.foes[0].max_bark
                if lessons is not None:
                    turns.append(about_the_fight(game, fight, game.bark, blows(game, fight)))
            if len(options) == 1:
                chosen = options[0]
            else:
                chosen = best_turn(game.imagine(luck.getrandbits(63)), mind, before, luck)
            game.pick(chosen)
            if game.fight is None:
                over = game.phase in ("won", "lost")
                if game.phase == "lost":
                    told.by = foes[0]
                else:
                    told.felled.update(foes)
                if lessons is not None:
                    end = _end_of(game, mind.walk) if over else 0.0
                    fights.append((turns, start, None if over else about_the_walk(game), end))
        told.picks.append(options.index(chosen) + 1)
    told.won, told.floors = game.phase == "won", game.floors_cleared
    told.bundle, told.charms = game.bundle, game.charms
    if lessons is not None:
        far = float(FLOORS + VICTORY if told.won else told.floors)
        if game.phase == "lost" and game.floor == FLOORS:
            far += HURT * (1 - feller)
        _learn(lessons, far, walks, places, fights)
    return told


def _learn(
    lessons: Lessons,
    far: float,
    walks: list[Row],
    places: list[tuple[Row, Row]],
    fights: list[tuple[list[Row], Row, Row | None, float]],
) -> None:
    for row in walks:
        _grow(lessons.walks, row, row)
        lessons.walks_far = [a + far * b for a, b in zip(lessons.walks_far, row, strict=True)]
        lessons.rows += 1
        lessons.squares += far * far
    for row, walk_row in places:
        _grow(lessons.places, row, row)
        _grow(lessons.places_walks, row, walk_row)
        lessons.places_far = [a + far * b for a, b in zip(lessons.places_far, row, strict=True)]
    for turns, start, after, end in fights:
        # What the fight changed: what the walk was worth after it, less what it was worth before.
        change = [(b if after else 0.0) - a for a, b in zip(start, after or start, strict=True)]
        summed = [0.0] * len(FIGHT)
        for row in turns:
            _grow(lessons.fights, row, row)
            summed = [a + b for a, b in zip(summed, row, strict=True)]
        _grow(lessons.fights_walks, summed, change)
        lessons.fights_far = [a + end * b for a, b in zip(lessons.fights_far, summed, strict=True)]


def solved(table: Table, right: Row, doubt: Row) -> tuple[Row, Row]:
    """Ridge regression: the weights, and the spread of each before the noise is known.

    `doubt` pulls a weight towards 0 until there are about as many rows that speak for another value.
    """
    size = len(right)
    left = [[*row, right[n]] + [float(n == m) for m in range(size)] for n, row in enumerate(table)]
    for n in range(size):
        left[n][n] += doubt[n]
    for n in range(size):
        pivot = left[n]
        for m in range(size):
            if m != n and left[m][n]:
                times = left[m][n] / pivot[n]
                left[m] = [a - times * b for a, b in zip(left[m], pivot, strict=True)]
    return [left[n][size] / left[n][n] for n in range(size)], [
        max(0.0, left[n][size + 1 + n] / left[n][n]) ** 0.5 for n in range(size)
    ]


DOUBT_WALK = [0.1] * (FLOORS + 1) + [5.0] * 7 + [60.0] * (2 * len(PLAIN)) + [20.0] * len(CHARMS)
DOUBT_PLACE, DOUBT_FIGHT = [20.0] * len(PLACE), [1.0] * len(FIGHT)


def fitted(lessons: Lessons, old: Mind, step: float, dare: float) -> Mind:
    """The mind after these lessons. `step` is how far it goes from the old one, from 0 to 1."""

    def on(before: Row, new: Row) -> Row:
        return [a + step * (b - a) for a, b in zip(before, new, strict=True)]

    walk_row, spread = solved(lessons.walks, lessons.walks_far, DOUBT_WALK)
    walk_row = on(old.walk, walk_row)
    missed = lessons.squares - 2 * dot(walk_row, lessons.walks_far)
    missed += dot(walk_row, [dot(line, walk_row) for line in lessons.walks])
    noise = (max(0.0, missed) / max(1.0, lessons.rows)) ** 0.5
    # A place is worth what the walk got further than expected after it.
    expected = [dot(line, walk_row) for line in lessons.places_walks]
    wanted = [a - b for a, b in zip(lessons.places_far, expected, strict=True)]
    place, spread_place = solved(lessons.places, wanted, DOUBT_PLACE)
    changes = [dot(line, walk_row) for line in lessons.fights_walks]
    wanted = [a + b for a, b in zip(lessons.fights_far, changes, strict=True)]
    fight, _ = solved(lessons.fights, wanted, DOUBT_FIGHT)
    return Mind(
        on(old.fight, fight),
        walk_row,
        on(old.place, place),
        [min(1.5, 3 * dare * noise * s) for s in spread],  # the rows of one walk are alike, so they say less
        [min(1.0, dare * noise * s) for s in spread_place],
    )
