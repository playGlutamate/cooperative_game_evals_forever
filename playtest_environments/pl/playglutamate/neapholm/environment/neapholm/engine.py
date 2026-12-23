"""The rules. Nothing here is random once an island has been made."""

from __future__ import annotations

import random
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from enum import StrEnum

RADIUS = 4
NIGHTS = 24
GOAL = 12
TOP = 6

FELL_TIMBER = 3
QUARRY_STONE = 3
COMB_TIMBER = 1
FIELD_FOOD = 2
FIELD_TIMBER = 1
HOUSE_TIMBER = 4
STAGE_TIMBER = 1
STAGE_STONE = 2
STAGES_PER_SHIP = 3
MAX_STAGES = 12
HALL_BEDS = 3
HOUSE_BEDS = 2
SALT_NIGHTS = 3

START_HANDS = 3
START_FOOD = 8
START_TIMBER = 4
START_STONE = 2

type Hex = tuple[int, int]

DIRECTIONS: dict[str, Hex] = {
    "east": (1, 0),
    "north-east": (1, -1),
    "north-west": (0, -1),
    "west": (-1, 0),
    "south-west": (-1, 1),
    "south-east": (0, 1),
}


class Ground(StrEnum):
    GRASS = "grass"
    WOOD = "wood"
    ROCK = "rock"
    SHALLOWS = "shallows"


class Built(StrEnum):
    NOTHING = ""
    HALL = "hall"
    HOUSE = "house"
    FIELD = "field"
    DYKE = "dyke"
    TOWER = "tower"


class Job(StrEnum):
    FELL = "fell"
    QUARRY = "quarry"
    COMB = "comb"
    FIELD = "field"
    HOUSE = "house"
    DYKE = "dyke"
    TOWER = "tower"
    SLEEP = "sleep"


class OrderError(ValueError):
    """The order breaks a rule, so nothing happened. The message says which rule."""


@dataclass(frozen=True, slots=True)
class Tile:
    height: int
    ground: Ground
    built: Built = Built.NOTHING
    salt: int = 0


@dataclass(frozen=True, slots=True)
class Night:
    """`tide` covers every tile lower than it. `gale` is where the wind comes from, or empty."""

    tide: int
    gale: str = ""


def _hexes() -> Iterator[Hex]:
    for r in range(-RADIUS, RADIUS + 1):
        for q in range(max(-RADIUS, -r - RADIUS), min(RADIUS, -r + RADIUS) + 1):
            yield q, r


HEXES: tuple[Hex, ...] = tuple(_hexes())


def name_of(at: Hex) -> str:
    """Rows are letters from the north, places in a row are numbers from the west. The middle is E5."""
    q, r = at
    return f"{chr(ord('A') + r + RADIUS)}{q - max(-RADIUS, -r - RADIUS) + 1}"


NAMES: dict[str, Hex] = {name_of(at): at for at in HEXES}


def step_to(at: Hex, direction: str) -> Hex:
    q, r = DIRECTIONS[direction]
    return at[0] + q, at[1] + r


NEIGHBOURS: dict[Hex, tuple[Hex, ...]] = {at: tuple(step_to(at, d) for d in DIRECTIONS) for at in HEXES}


@dataclass(slots=True)
class Island:
    tiles: dict[Hex, Tile]
    nights: tuple[Night, ...]
    night: int = 0
    hands: int = START_HANDS
    idle: int = START_HANDS
    food: int = START_FOOD
    timber: int = START_TIMBER
    stone: int = START_STONE
    stages: int = 0
    ships: int = 0
    flooded: tuple[Hex, ...] = ()
    news: tuple[str, ...] = field(default=())

    def copy(self) -> Island:
        return replace(self, tiles=dict(self.tiles))

    @property
    def over(self) -> bool:
        return self.hands == 0 or self.night >= len(self.nights)

    @property
    def beds(self) -> int:
        beds = {Built.HALL: HALL_BEDS, Built.HOUSE: HOUSE_BEDS}
        return sum(beds.get(t.built, 0) for t in self.tiles.values())

    def tower(self) -> Hex | None:
        return next((at for at, t in self.tiles.items() if t.built is Built.TOWER), None)


def flood(tiles: dict[Hex, Tile], tide: float) -> set[Hex]:
    """The sea comes in from the edge of the map and passes only over tiles lower than the tide."""
    wet = {at for at, t in tiles.items() if t.height < tide and any(n not in tiles for n in NEIGHBOURS[at])}
    front = list(wet)
    while front:
        for near in NEIGHBOURS[front.pop()]:
            if near in tiles and near not in wet and tiles[near].height < tide:
                wet.add(near)
                front.append(near)
    return wet


def refuse(island: Island, job: Job, at: Hex | None) -> str:
    """Why this order cannot be done now. Empty if it can."""
    if island.over:
        return "The game is over."
    if job is Job.SLEEP:
        return ""
    if island.idle == 0:
        return "Nobody is idle. Sleep to end the day."
    if job is Job.COMB:
        return ""
    if at is None or at not in island.tiles:
        return f"{job} needs a tile from A1 to {name_of(HEXES[-1])}."
    tile, name = island.tiles[at], name_of(at)
    needs_timber = {Job.FIELD: FIELD_TIMBER, Job.HOUSE: HOUSE_TIMBER, Job.TOWER: STAGE_TIMBER}.get(job, 0)
    needs_stone = STAGE_STONE if job is Job.TOWER else 0
    free_grass = tile.ground is Ground.GRASS and tile.built is Built.NOTHING
    problem = ""
    match job:
        case Job.FELL if tile.ground is not Ground.WOOD:
            problem = f"{name} has no trees."
        case Job.QUARRY if tile.ground is not Ground.ROCK or tile.built is not Built.NOTHING:
            problem = f"{name} is not bare rock."
        case Job.QUARRY if tile.height <= 1:
            problem = f"The rock at {name} is worn down to height 1."
        case Job.FIELD | Job.HOUSE if not free_grass:
            problem = f"{name} is not empty grass."
        case Job.FIELD if tile.salt:
            problem = f"{name} is still salty."
        case Job.DYKE if tile.ground is Ground.WOOD or tile.built not in (Built.NOTHING, Built.DYKE):
            problem = f"{name} is not clear: a dyke needs a tile without trees or buildings."
        case Job.DYKE if tile.height >= TOP:
            problem = f"The dyke at {name} is as high as it goes."
        case Job.TOWER:
            standing = island.tower()
            if standing is not None and standing != at:
                problem = f"The lighthouse stands at {name_of(standing)}, and there is only one."
            elif standing is None and not free_grass and tile.ground is not Ground.ROCK:
                problem = f"{name} is not empty grass or bare rock."
            elif island.stages >= MAX_STAGES:
                problem = "The lighthouse is as tall as it goes."
        case _:
            pass
    if problem:
        return problem
    if needs_timber > island.timber or needs_stone > island.stone:
        return f"{job} costs {needs_timber} timber and {needs_stone} stone."
    return ""


def order(island: Island, job: Job, at: Hex | None = None) -> None:
    """Changes the island, or raises OrderError and changes nothing."""
    if problem := refuse(island, job, at):
        raise OrderError(problem)
    if job is Job.SLEEP:
        _sleep(island)
        return
    island.idle -= 1
    if job is Job.COMB:
        island.timber += COMB_TIMBER
        return
    assert at is not None
    tiles, tile = island.tiles, island.tiles[at]
    match job:
        case Job.FELL:
            island.timber += FELL_TIMBER
            tiles[at] = replace(tile, ground=Ground.GRASS)
        case Job.QUARRY:
            island.stone += QUARRY_STONE
            tiles[at] = replace(tile, height=tile.height - 1)
        case Job.FIELD:
            island.timber -= FIELD_TIMBER
            tiles[at] = replace(tile, built=Built.FIELD)
        case Job.HOUSE:
            island.timber -= HOUSE_TIMBER
            tiles[at] = replace(tile, built=Built.HOUSE)
        case Job.DYKE:
            tiles[at] = Tile(tile.height + 1, Ground.GRASS, Built.DYKE)
        case Job.TOWER:
            island.timber -= STAGE_TIMBER
            island.stone -= STAGE_STONE
            island.stages += 1
            tiles[at] = replace(tile, built=Built.TOWER)


def _sleep(island: Island) -> None:
    """The night: tide, gale, lamp. Then the morning: harvest, breakfast, newcomers."""
    tonight, tiles, news = island.nights[island.night], island.tiles, []
    wet = flood(tiles, tonight.tide)
    lost: list[str] = []
    for at in sorted(wet, key=HEXES.index):
        tile = tiles[at]
        if tile.ground is Ground.SHALLOWS:
            continue
        match tile.built:
            case Built.TOWER:
                island.stages -= 1
                news.append("The sea took a stage of the lighthouse.")
                if island.stages == 0:
                    tile = replace(tile, built=Built.NOTHING)
            case Built.HALL | Built.HOUSE | Built.FIELD:
                lost.append(f"the {tile.built} at {name_of(at)}")
                tile = replace(tile, built=Built.NOTHING)
            case _:
                pass
        tiles[at] = replace(tile, salt=SALT_NIGHTS)
    if lost:
        news.append(f"The sea took {', '.join(lost)}.")

    if tonight.gale:
        struck = [
            at
            for at, t in tiles.items()
            if t.built is Built.DYKE
            and at not in wet
            and ((near := step_to(at, tonight.gale)) in wet or near not in tiles)
        ]
        for at in struck:
            tiles[at] = replace(tiles[at], height=tiles[at].height - 1)
        if struck:
            news.append(f"The gale wore down the dyke at {', '.join(map(name_of, struck))}.")

    lamp, came, landed = island.tower(), island.stages // STAGES_PER_SHIP, 0
    if came and lamp in wet:
        news.append("The lamp was out: the lighthouse stood in water.")
    elif came and island.timber == 0:
        news.append("The lamp was out: there was no timber to burn.")
    elif came:
        island.timber -= 1
        island.ships += came
        landed = came
        news.append(f"{came} ship{'s' * (came > 1)} came home by the light.")

    for at, tile in tiles.items():
        if at in wet:
            continue
        if tile.ground is Ground.SHALLOWS:
            # This was the first dry night.
            tiles[at] = Tile(tile.height, Ground.GRASS, salt=SALT_NIGHTS - 1)
            news.append(f"{name_of(at)} stayed dry and is land now.")
        elif tile.salt:
            tiles[at] = replace(tile, salt=tile.salt - 1)

    island.food += FIELD_FOOD * sum(t.built is Built.FIELD for t in tiles.values())
    beds = island.beds
    if beds < island.hands:
        news.append(f"{island.hands - beds} left without a bed.")
        island.hands = beds
    if island.food < island.hands:
        news.append(f"{island.hands - island.food} left hungry.")
        island.hands = island.food
    island.food -= island.hands
    settlers = min(landed, beds - island.hands, island.food)
    if island.hands and settlers > 0:
        island.hands += settlers
        news.append(f"{settlers} stayed.")
    island.night += 1
    island.idle = island.hands
    island.flooded = tuple(sorted(wet, key=HEXES.index))
    island.news = tuple(news)


def make_nights(rng: random.Random) -> tuple[Night, ...]:
    """Spring and neap tides on a sea that rises by three in all. Gales come from the seventh night."""
    nights: list[Night] = []
    phase = rng.randrange(3)
    winds = list(DIRECTIONS)
    prevailing = rng.randrange(len(winds))
    for n in range(NIGHTS):
        base = 1 + (n * 3) // NIGHTS
        spring = (n + phase) % 5 == 4
        tide = base + int(spring or n == NIGHTS - 2)
        gale = ""
        if n >= 6 and (n + phase) % 4 == 1:
            gale = winds[(prevailing + rng.choice((-1, 0, 0, 1))) % len(winds)]
        nights.append(Night(tide, gale))
    return tuple(nights)


def make_island(seed: int) -> Island:
    """The first island this seed gives that is fair to live on."""
    rng = random.Random(seed)
    while True:
        tiles = _land(rng)
        grounds = [t.ground for t in tiles.values()]
        low = sum(t.height == 1 for t in tiles.values())
        if (
            tiles[0, 0].height == 3
            and 30 <= len(grounds) - grounds.count(Ground.SHALLOWS) <= 40
            and grounds.count(Ground.WOOD) >= 7
            and 4 <= grounds.count(Ground.ROCK) <= 7
            and low >= 8
        ):
            tiles[0, 0] = Tile(4, Ground.GRASS, Built.HALL)
            return Island(tiles, make_nights(rng))


def _land(rng: random.Random) -> dict[Hex, Tile]:
    noise = {at: rng.random() for at in HEXES}
    smooth = {at: (2 * noise[at] + sum(noise.get(n, 0.5) for n in NEIGHBOURS[at])) / 8 for at in HEXES}
    lean = rng.choice(list(DIRECTIONS.values()))
    tiles: dict[Hex, Tile] = {}
    for at in HEXES:
        q, r = at
        away = max(abs(q), abs(r), abs(q + r))
        tilt = 0.16 * (q * lean[0] + r * lean[1] + (q + r) * (lean[0] + lean[1])) / 2
        height = max(0, min(5, round(3.4 - 0.85 * away + 7 * (smooth[at] - 0.5) + tilt)))
        if height == 0:
            tiles[at] = Tile(0, Ground.SHALLOWS)
            continue
        roll = rng.random()
        if height >= 3 and roll < 0.55:
            ground = Ground.ROCK
        elif roll < 0.35:
            ground = Ground.WOOD
        else:
            ground = Ground.GRASS
        tiles[at] = Tile(height, ground)
    return tiles
