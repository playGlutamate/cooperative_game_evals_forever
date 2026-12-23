"""The rules and the island in plain words. Agents read exactly this."""

from __future__ import annotations

from . import engine as e
from .engine import Built, Craft, Ground, Hex, Island

LETTERS = {Ground.GRASS: "g", Ground.WOOD: "w", Ground.ROCK: "r", Ground.SHALLOWS: "~"}
BUILT_LETTERS = {
    Built.HALL: "H",
    Built.HOUSE: "h",
    Built.BIG_HOUSE: "b",
    Built.FIELD: "f",
    Built.DYKE: "d",
    Built.TOWER: "T",
}

CRAFTS = {
    Craft.DYKER: f"a day's work raises a dyke by {e.CRAFT_DYKE} instead of 1",
    Craft.FARMER: f"a tended field gives {e.CRAFT_FOOD} food instead of {e.FIELD_FOOD}",
    Craft.CARPENTER: f"every house has {e.CRAFT_BEDS} beds instead of {e.HOUSE_BEDS}, old ones too",
    Craft.FORESTER: (
        f"a wood gives {e.CRAFT_TIMBER} timber instead of {e.FELL_TIMBER}, "
        f"and the beach {e.CRAFT_COMB} instead of {e.COMB_TIMBER}"
    ),
}
_CRAFT_LINES = "\n".join(f"  {craft:<11}{what}" for craft, what in CRAFTS.items())

_MASTER_NIGHTS = ", ".join(map(str, e.MASTER_NIGHTS[:-1])) + f" and {e.MASTER_NIGHTS[-1]}"

RULES = f"""\
NEAPHOLM: keep a small island above a rising sea for {e.NIGHTS} nights.
You win if {e.GOAL} people or more wake up on the last morning.

THE MAP is {len(e.HEXES)} hexagons in rows A (north) to I (south), numbered from the west. The middle is E5.
Every tile has a height. Neighbours lie east, west, north-east, north-west, south-east and south-west.

BY DAY every person does one job:
  fell TILE    cut down a wood: +{e.FELL_TIMBER} timber, and the tile becomes grass
  quarry TILE  +{e.QUARRY_STONE} stone from bare rock, which gets 1 lower. Rock of height 1 gives no more
  comb         +{e.COMB_TIMBER} timber from the beach
  field TILE   on empty grass without salt, for {e.FIELD_TIMBER} timber. If tended, {e.FIELD_FOOD} food a day
  house TILE   on empty grass, for {e.HOUSE_TIMBER} timber. {e.HOUSE_BEDS} beds. The hall has {e.HALL_BEDS}.
               On a house: a second floor for {e.FLOOR_TIMBER} timber, which doubles its beds
  dyke TILE    raise a tile by 1, up to {e.TOP}, for nothing but the work. It must have no wood and
               no building. Nothing else can be built on a dyke, and a rock with a dyke
               on it gives no more stone. You can start a dyke in the shallows
  tower TILE   add one stage to the lighthouse, for {e.STAGE_TIMBER} timber and {e.STAGE_STONE} stone.
               There is only one lighthouse, on empty grass or bare rock, with {e.MAX_STAGES} stages at most
  beacon       for {e.BEACON_TIMBER} timber, on day {e.GREAT_NIGHT} only. See THE GREAT SHIP
  sleep        end the day. Whoever is idle tends one field, and only a tended field gives food
An old lighthouse with {e.START_STAGES} stages already stands on the island. One more lights the lamp.

THE MASTERS. Three times a master comes ashore, who can teach the whole island one of two crafts for good:
{_CRAFT_LINES}
  learn CRAFT  choose. It takes nobody's time, and the master waits as long as you like
They come with the first ship from night {_MASTER_NIGHTS} on, but never while another is waiting.
The third brings back the two crafts that you refused. So you can know three of the four in the end, and
what you decide is the order, and which one to do without.

THE GREAT SHIP passes on night {e.GREAT_NIGHT}. If the beacon was lit that day,
{e.GREAT_PEOPLE} people come ashore before breakfast with {e.GREAT_FOOD} food, whether you are ready or not.
They need beds and food like everybody else.

BY NIGHT, in this order:
  1. The tide comes in from the edge of the map. It covers a tile if the tile is lower than the tide AND the
     water can reach it over other covered tiles. So low land stays dry inside an
     unbroken ring that is high enough.
     Water destroys the hall, houses and fields, and takes one stage off the lighthouse. Dykes survive it.
     The land it covered is salty: no new field there until it has been dry for {e.SALT_NIGHTS} nights.
  2. If there is a gale, every dyke that stayed dry and has water next to it on the side the wind comes
     from gets 1 lower. Beyond the edge of the map is water.
  3. The lamp burns 1 timber if the lighthouse has {e.STAGES_PER_SHIP} stages or more and stands dry. Every
     {e.STAGES_PER_SHIP} stages bring 1 ship home that night.
     Without timber the lamp is out and no ship comes.
  4. Shallows that stayed dry become salty grass. That night is the first of the {e.SALT_NIGHTS} dry ones.
IN THE MORNING:
  5. Tended fields give food. People without a bed leave. Everyone eats 1 food, and people without food leave.
  6. One person from each ship stays, if there is a bed and 1 more food left over for each of them.
     They work from that day on. Apart from the great ship, nobody arrives in any other way.

Nothing is random. The tide table below is exact for the whole game."""


def _cell(island: Island, at: Hex) -> str:
    tile = island.tiles[at]
    letter = BUILT_LETTERS.get(tile.built) or LETTERS[tile.ground]
    return f"{tile.height}{letter}{'*' if tile.salt else ' '}"


def draw_map(island: Island) -> str:
    rows = []
    for r in range(-e.RADIUS, e.RADIUS + 1):
        row = [at for at in e.HEXES if at[1] == r]
        cells = "   ".join(_cell(island, at) for at in row)
        rows.append(f"{chr(ord('A') + r + e.RADIUS)}  {'   ' * abs(r)}{cells}".rstrip())
    return "\n".join(rows)


LEGEND = (
    "number = height, g grass, w wood, r rock, ~ shallows, H hall, h house, b big house, f field, d dyke, "
    "T lighthouse, * salty. Each row starts at 1 in the west."
)


def names(tiles: list[Hex]) -> str:
    return " ".join(e.name_of(at) for at in tiles) or "none"


def tide_table(island: Island) -> str:
    coming = [
        f"{number + 1}:{night.tide}" + (f" gale from the {night.gale}" if night.gale else "")
        for number, night in enumerate(island.nights)
        if number >= island.night
    ]
    return ", ".join(coming)


def _masters(island: Island) -> list[str]:
    lines = []
    if island.known:
        lines.append(f"Crafts you know: {', '.join(island.known)}.")
    if island.offer:
        lines.append(f"A master is here. Learn one: {' or '.join(island.offer)}.")
    for number in range(island.met, len(e.MASTER_NIGHTS)):
        pair = island.masters[2 * number : 2 * number + 2]
        teaches = " or ".join(pair) if pair else "one of the two crafts that you refused"
        lines.append(f"Master to come, from night {e.MASTER_NIGHTS[number]}: {teaches}.")
    return lines


def describe(island: Island) -> str:
    """All there is to know, since nothing is hidden."""
    parts = [*island.news, draw_map(island), LEGEND]
    stock = f"{island.food} food, {island.timber} timber, {island.stone} stone"
    built = f"lighthouse {island.stages} of {e.MAX_STAGES} stages, {island.ships} ships so far"
    if island.over:
        end = "You won!" if island.hands >= e.GOAL else "You lost."
        parts.append(f"The game is over after night {island.night}. {island.hands} people are here. {end}")
        return "\n".join(parts)
    parts.append(
        f"Day {island.night + 1} of {e.NIGHTS}. {island.hands} people ({island.idle} idle), "
        f"{island.beds} beds, {island.fields} fields, {stock}, {built}."
    )
    parts.extend(_masters(island))
    if island.beacon and island.night < e.GREAT_NIGHT:
        parts.append("The beacon is lit for the great ship.")
    parts.append(f"Tides, night:height: {tide_table(island)}")
    wet = e.flood(island.tiles, island.nights[island.night].tide)
    land = [at for at in e.HEXES if at in wet and island.tiles[at].ground is not Ground.SHALLOWS]
    parts.append(f"Land that tonight's tide would cover as things stand: {names(land)}")
    return "\n".join(parts)
