"""The keeper: the best player of Neapholm that we have. Your island has to beat this one.

It picks a patch of land to wall off, most often around the hall, and works by the tide table. Which patch, and
how fast to grow, is a `Style`. `search` plays many games with other styles on one island and keeps the best.
It grew out of `baselines/keeper.py` and is frozen, so that a score stays what it was.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace

from neapholm.engine import (
    FLOOR_TIMBER,
    GREAT_NIGHT,
    GREAT_PEOPLE,
    HEXES,
    MAX_STAGES,
    NEIGHBOURS,
    STAGES_PER_SHIP,
    Built,
    Craft,
    Ground,
    Hex,
    Island,
    Job,
    Tile,
    learn,
    name_of,
    order,
    refuse,
)

# With so much timber, a hand is better in the fields than on the beach.
PLENTY = 70
HALL = (0, 0)
# How often it settles around another hill than the one with the hall.
ELSEWHERE = 0.4

type Order = tuple[Job, Hex | Craft | None]


@dataclass(frozen=True, slots=True)
class Style:
    patch: frozenset[Hex]
    site: Hex
    lamp_after: int = 2
    stages: int = 6
    look_ahead: int = 3
    spare_food: float = 1.0
    people: int = 14
    # Whether to call in the great ship, and from which day on to make room for it.
    beacon: bool = False
    room_from: int = 14
    # Which craft to learn when there is a choice, the best first.
    crafts: tuple[Craft, ...] = tuple(Craft)


@dataclass(frozen=True, slots=True)
class Game:
    island: Island
    orders: tuple[Order, ...]


COAST = frozenset(at for at in HEXES if any(n not in HEXES for n in NEIGHBOURS[at]))
NEAR = {at: frozenset(NEIGHBOURS[at]) for at in HEXES}


def flood(tiles: dict[Hex, Tile], tide: int) -> set[Hex]:
    """What the engine's own `flood` finds, but faster."""
    low = {at for at, tile in tiles.items() if tile.height < tide}
    wet = low & COAST
    front = list(wet)
    while front:
        new = (NEAR[front.pop()] & low) - wet
        wet |= new
        front.extend(new)
    return wet


def edge_of(patch: frozenset[Hex]) -> list[Hex]:
    return sorted({n for at in patch for n in NEIGHBOURS[at]} - patch)


def choose_patch(start: Island, rng: random.Random, centre: Hex, size: int) -> frozenset[Hex]:
    """A patch of about this size that is cheap to wall off up to the highest tide."""
    high = max(night.tide for night in start.nights)

    def cost(patch: frozenset[Hex]) -> float:
        edge = edge_of(patch)
        if any(at not in start.tiles for at in edge):
            return 1e9
        return sum(max(0, high - start.tiles[at].height) for at in edge) + 4 * abs(len(patch) - size)

    patch = best = frozenset({centre})
    now = least = cost(patch)
    for turn in range(500):
        at = rng.choice(HEXES)
        if at == centre or not any(n in patch for n in NEIGHBOURS[at]):
            continue
        trial = patch ^ {at}
        found = cost(trial)
        if found <= now + rng.random() * 3 * (1 - turn / 500):
            patch, now = trial, found
            if now < least:
                best, least = patch, now
    return best


def next_order(island: Island, style: Style) -> tuple[Job, Hex | None]:
    """The most pressing job right now."""
    tiles, left = island.tiles, len(island.nights) - island.night
    edge = edge_of(style.patch)
    wall = {at for at in edge if at in tiles}

    def can(job: Job, at: Hex | None = None) -> bool:
        return not refuse(island, job, at)

    def timber() -> Order:
        trees = [at for at, t in tiles.items() if t.ground is Ground.WOOD]
        if not trees:
            return Job.COMB, None
        return Job.FELL, min(trees, key=lambda at: (at not in wall, at not in style.patch, tiles[at].height))

    if style.beacon and can(Job.BEACON):
        return Job.BEACON, None

    # Walls first, if the coming nights would get in.
    ahead = island.nights[island.night : island.night + style.look_ahead]
    for days, night in enumerate(ahead):
        low = [at for at in wall if tiles[at].height < night.tide]
        needed = sum(night.tide - tiles[at].height for at in low)
        wet = flood(tiles, night.tide)
        at_risk = any(tiles[at].built for at in style.patch if at in wet)
        if low and at_risk and needed > island.hands * (days - 1):
            at = max(low, key=lambda at: (tiles[at].height, at))
            if tiles[at].ground is Ground.WOOD:
                return Job.FELL, at
            if can(Job.DYKE, at):
                return Job.DYKE, at

    fields = island.fields
    peak = max(night.tide for night in ahead)
    danger = flood(tiles, peak)
    grass = [at for at, t in tiles.items() if t.ground is Ground.GRASS and not t.built and not t.salt]
    grass = [at for at in grass if at != style.site and at not in danger]
    outer = [at for at in grass if at not in style.patch and at not in wall]
    inner = [at for at in grass if at in style.patch]

    income = island.field_food * fields
    hungry = (
        island.food + income * left < island.hands * left * style.spare_food + 2 or income < island.hands - 1
    )
    if hungry and left > 2 and (outer or inner):
        if not island.timber:
            return timber()
        return Job.FIELD, max(outer or inner, key=lambda at: (tiles[at].height, at))

    # The lighthouse, stage by stage, once a few fields are up.
    if fields >= style.lamp_after and island.stages < min(style.stages, MAX_STAGES) and left > 3:
        if can(Job.TOWER, style.site):
            return Job.TOWER, style.site
        rocks = [at for at, t in tiles.items() if t.ground is Ground.ROCK and at != style.site]
        rocks = [at for at in rocks if can(Job.QUARRY, at)]
        if island.timber < 1:
            return timber()
        if island.stone < 2 and rocks:
            return Job.QUARRY, max(
                rocks, key=lambda at: (at not in wall, at in style.patch, tiles[at].height)
            )

    to_come = GREAT_PEOPLE if style.beacon and style.room_from <= island.night < GREAT_NIGHT else 3
    if island.beds < min(style.people, island.hands + to_come) and left > 1:
        spots = [at for at in HEXES if at != style.site and at in style.patch and at not in danger]
        spots = [at for at in spots if tiles[at].ground is Ground.GRASS and not tiles[at].built]
        if not spots:
            # High ground outside the ring will do, if it stays dry to the end.
            sea = flood(tiles, max(night.tide for night in island.nights[island.night :]))
            free = [at for at in HEXES if at not in sea and at != style.site]
            spots = [at for at in free if tiles[at].ground is Ground.GRASS and not tiles[at].built]
        if spots:
            if island.timber < 4:
                return timber()
            return Job.HOUSE, max(spots, key=lambda at: (tiles[at].height, at))
        floors = [at for at in HEXES if tiles[at].built is Built.HOUSE and at not in danger]
        if floors:
            if island.timber < FLOOR_TIMBER:
                return timber()
            return Job.HOUSE, floors[0]
    if island.stages >= 3 and island.timber < 3:
        return timber()
    low = [at for at in wall if tiles[at].height < max(n.tide for n in island.nights[island.night :])]
    low = [at for at in low if tiles[at].ground is Ground.WOOD or can(Job.DYKE, at)]
    if low:
        at = max(low, key=lambda at: (-tiles[at].height, at))
        return (Job.FELL if tiles[at].ground is Ground.WOOD else Job.DYKE), at
    return timber()


def spare_hands(island: Island, style: Style) -> int:
    """How many can work today, when enough stay idle to tend the fields for tomorrow's breakfast."""
    left = len(island.nights) - island.night
    mouths = island.hands + island.stages // STAGES_PER_SHIP
    stock = max(0, island.food - style.spare_food * island.hands) / min(left, 4)
    tenders = math.ceil(max(0.0, mouths - stock) / island.field_food)
    return max(0, island.idle - min(tenders, island.fields))


def play(start: Island, style: Style) -> Game:
    island, orders = start.copy(), []
    while not island.over:
        if island.offer:
            craft = min(island.offer, key=style.crafts.index)
            learn(island, craft)
            orders.append((Job.LEARN, craft))
        light = style.beacon and not refuse(island, Job.BEACON, None)
        job, at = next_order(island, style) if light or spare_hands(island, style) else (Job.SLEEP, None)
        if job is Job.COMB and island.timber > PLENTY and island.idle <= island.fields:
            job = Job.SLEEP
        if refuse(island, job, at):
            job, at = Job.COMB, None
        order(island, job, at)
        orders.append((job, at))
    return Game(island, tuple(orders))


def say(order: Order) -> str:
    """The order as a player would write it."""
    job, what = order
    if what is None:
        return str(job)
    return f"{job} {what if isinstance(what, Craft) else name_of(what)}"


def score(game: Game) -> tuple[int, int, int]:
    return game.island.hands, game.island.ships, game.island.night


def random_style(start: Island, rng: random.Random) -> Style:
    """Most often around the hall. But the hall stands above every tide, so another hill will do as well."""
    centre, with_tower = HALL, True
    if rng.random() < ELSEWHERE:
        inland = [at for at in HEXES if all(n in start.tiles for n in NEIGHBOURS[at])]
        centre = max(rng.sample(inland, 4), key=lambda at: start.tiles[at].height)
        with_tower = rng.random() < 0.5
    patch = choose_patch(start, rng, centre, rng.randrange(8, 32))
    site = start.tower()
    assert site is not None
    return vary(Style(patch | {site} if with_tower else patch, site), rng)


def vary(style: Style, rng: random.Random) -> Style:
    return replace(
        style,
        lamp_after=rng.randrange(1, 5),
        stages=rng.choice((3, 6, 6, 9, 9, 12)),
        look_ahead=rng.randrange(1, 7),
        spare_food=rng.choice((0.5, 0.7, 0.85, 1.0, 1.2)),
        people=rng.randrange(10, 60),
        beacon=rng.random() < 0.7,
        room_from=rng.randrange(8, 19),
        crafts=tuple(rng.sample(list(Craft), len(Craft))),
    )


def search(start: Island, tries: int, luck: int) -> Game:
    rng = random.Random(luck)
    style = random_style(start, rng)
    best = play(start, style)
    for turn in range(tries):
        trial = random_style(start, rng) if turn < tries // 2 else vary(style, rng)
        found = play(start, trial)
        if score(found) > score(best):
            best, style = found, trial
    return best
