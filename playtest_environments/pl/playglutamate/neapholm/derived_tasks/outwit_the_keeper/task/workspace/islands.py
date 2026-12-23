"""Reads an island that somebody designed, and refuses what is outside the game's limits."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import chain, repeat
from pathlib import Path

from neapholm.engine import (
    DIRECTIONS,
    GALES_ALWAYS_FROM,
    GALES_FROM,
    GALES_OFTEN_FROM,
    HEXES,
    NEAR_HALL,
    NIGHTS,
    RADIUS,
    START_STAGES,
    Built,
    Craft,
    Ground,
    Hex,
    Island,
    Job,
    Night,
    Tile,
    name_of,
)
from neapholm.env import Neapholm, read_order, to_json

from interfaces import Action, ReplayStep

MAX_BYTES, MAX_ORDERS = 65536, 1200
KEYS = {"map", "phase", "winds", "masters", "plan"}
HALL, HALL_HEIGHT, TOP_GROUND, ROCK_FROM = (0, 0), 4, 5, 3
WINDS = 11
LETTERS = {"g": Ground.GRASS, "w": Ground.WOOD, "r": Ground.ROCK, "~": Ground.SHALLOWS}
LETTERS |= {"H": Ground.GRASS, "T": Ground.ROCK}
# The least and the most of each on the first 20,000 islands that `make_island` gives.
LIMITS = {
    "tiles of land": (30, 40),
    "tiles of height 1": (8, 30),
    "tiles of height 3 or more": (1, 16),
    "tiles of height 4 or more": (1, 7),
    "tiles of height 5": (0, 1),
    "woods": (7, 22),
    "rocks, with the lighthouse": (3, 7),
}


class BadDesignError(ValueError):
    """The file does not describe an island. The message says what is wrong."""


@dataclass(frozen=True, slots=True)
class Design:
    island: Island
    plan: tuple[Action, ...]


def _sequence(data: dict[str, object], key: str) -> list[object]:
    found = data[key]
    if not isinstance(found, list):
        raise BadDesignError(f"{key} must be a list")
    return found


def read_map(rows: Sequence[object]) -> dict[Hex, Tile]:
    """Nine rows of tiles, such as `3g` or `0~`, as `draw_map` in `neapholm/text.py` prints them."""
    tiles: dict[Hex, Tile] = {}
    if len(rows) != 2 * RADIUS + 1:
        raise BadDesignError(f"map must have {2 * RADIUS + 1} rows")
    for r, row in enumerate(rows, -RADIUS):
        places = [at for at in HEXES if at[1] == r]
        cells = row.split() if isinstance(row, str) else []
        if len(cells) != len(places):
            raise BadDesignError(f"row {name_of(places[0])[0]} of the map must have {len(places)} tiles")
        for at, cell in zip(places, cells, strict=True):
            if len(cell) != 2 or cell[0] not in "012345" or cell[1] not in LETTERS:
                expected = f"a height, 0 to 5, and one of {' '.join(LETTERS)}"
                raise BadDesignError(f"{name_of(at)} is {cell[:8]!r}: expected {expected}")
            built = {"H": Built.HALL, "T": Built.TOWER}.get(cell[1], Built.NOTHING)
            tiles[at] = Tile(int(cell[0]), LETTERS[cell[1]], built)
    return tiles


def check_map(tiles: dict[Hex, Tile]) -> None:
    for at, tile in tiles.items():
        if (tile.height == 0) != (tile.ground is Ground.SHALLOWS):
            raise BadDesignError(f"{name_of(at)}: tiles of height 0 are shallows (~), and no others are")
        if tile.ground is Ground.ROCK and tile.height < ROCK_FROM:
            raise BadDesignError(f"{name_of(at)}: rock is only found at height {ROCK_FROM} or more")
        if tile.ground is Ground.WOOD and tile.height >= ROCK_FROM:
            raise BadDesignError(f"{name_of(at)}: woods only grow below height {ROCK_FROM}")
        if (tile.built is Built.HALL) != (at == HALL):
            raise BadDesignError(f"the hall (H) stands at {name_of(HALL)} and nowhere else")
    if tiles[HALL].height != HALL_HEIGHT:
        raise BadDesignError(f"the hall stands at height {HALL_HEIGHT}")
    towers = [at for at, tile in tiles.items() if tile.built is Built.TOWER]
    if len(towers) != 1 or towers[0] not in NEAR_HALL:
        raise BadDesignError("there must be one lighthouse (T), at most 2 tiles from the hall")
    crags = [tiles[at].height for at in NEAR_HALL if tiles[at].ground is Ground.ROCK]
    if tiles[towers[0]].height < max(crags):
        raise BadDesignError("the lighthouse stands on the highest rock within 2 tiles of the hall")
    heights = [tile.height for tile in tiles.values()]
    grounds = [tile.ground for tile in tiles.values()]
    counts = (
        sum(h > 0 for h in heights),
        heights.count(1),
        sum(h >= 3 for h in heights),
        sum(h >= 4 for h in heights),
        heights.count(5),
        grounds.count(Ground.WOOD),
        grounds.count(Ground.ROCK),
    )
    for (what, (least, most)), count in zip(LIMITS.items(), counts, strict=True):
        if not least <= count <= most:
            raise BadDesignError(f"{count} {what}: an island has {least} to {most}")


def make_nights(phase: object, winds: Sequence[object]) -> tuple[Night, ...]:
    """The tide table the game makes, but you choose when spring tides fall and where each gale comes from."""
    if type(phase) is not int or phase not in range(3):
        raise BadDesignError("phase must be 0, 1 or 2")
    if len(winds) != WINDS or any(wind not in list(DIRECTIONS) for wind in winds):
        raise BadDesignError(f"winds must be {WINDS} of: {', '.join(DIRECTIONS)}")
    around = list(DIRECTIONS)
    turns = {around.index(str(wind)) for wind in winds}
    if not any(turns <= {(middle + turn) % 6 for turn in (-1, 0, 1)} for middle in range(6)):
        raise BadDesignError("all winds must come from three directions next to each other")
    nights, coming = [], iter(winds)
    for n in range(NIGHTS):
        tide = 1 + n * 3 // NIGHTS + int((n + phase) % 5 == 4 or n == NIGHTS - 2)
        every = 4 if n + 1 < GALES_OFTEN_FROM else 2 if n + 1 < GALES_ALWAYS_FROM else 1
        gale = n + 1 >= GALES_FROM and (n + phase) % every == 1 % every
        nights.append(Night(tide, str(next(coming)) if gale else ""))
    return tuple(nights)


def read_design(path: Path) -> Design:
    if path.is_symlink() or not path.is_file():
        raise BadDesignError(f"{path.name} is missing or not an ordinary file")
    if path.stat().st_size > MAX_BYTES:
        raise BadDesignError(f"{path.name} has more than {MAX_BYTES} bytes")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise BadDesignError(f"{path.name} is not valid JSON") from error
    if not isinstance(data, dict) or set(data) != KEYS:
        raise BadDesignError(f"the design must have exactly: {', '.join(sorted(KEYS))}")
    tiles = read_map(_sequence(data, "map"))
    check_map(tiles)
    nights = make_nights(data["phase"], _sequence(data, "winds"))
    masters = _sequence(data, "masters")
    if len(masters) != len(Craft) or any(craft not in masters for craft in Craft):
        raise BadDesignError(f"masters must be these four, in your order: {', '.join(Craft)}")
    orders = _sequence(data, "plan")
    if len(orders) > MAX_ORDERS:
        raise BadDesignError(f"plan has {len(orders)} orders, {MAX_ORDERS} at most")
    plan = tuple(_read_order(number, text) for number, text in enumerate(orders, 1))
    crafts = tuple(Craft(str(craft)) for craft in masters)
    return Design(Island(tiles, nights, stages=START_STAGES, masters=crafts), plan)


def _read_order(number: int, text: object) -> Action:
    action = read_order(text)
    if action is None or action.name not in list(Job):
        raise BadDesignError(f"order {number} of the plan cannot be read: {str(text)[:40]!r}")
    return action


def carry_out(design: Design) -> tuple[Island, tuple[ReplayStep, ...]]:
    """Plays the plan. Orders that are not possible are skipped, and at the end everybody sleeps.

    Returns the island after the last night, and each step that changed something.
    """
    game, steps = Neapholm(), []
    game.load_state(to_json(design.island))
    rest = Action(Job.SLEEP.value)
    for action in chain(design.plan, repeat(rest)):
        if game.island.over:
            break
        result = game.step(action)
        if result.changed:
            steps.append(ReplayStep(action, result.state, result.message))
    return game.island, tuple(steps)
