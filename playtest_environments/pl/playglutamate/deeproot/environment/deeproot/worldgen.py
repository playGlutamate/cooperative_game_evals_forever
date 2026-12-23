"""Seeded world generation. Integers and simple float arithmetic only, so all machines agree."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from deeproot.blocks import AIR, ID, LAYER, ROW, SX, SY, SZ, VOLUME

CX, CZ = SX // 2, SZ // 2
WATER_LEVEL = 25
# The Rootworld lies below the two sealing layers of deeprock, which only an iron pick can break.
SEAL_LOW, SEAL_HIGH = 14, 15
SNOW_LINE = 33

_MASK = (1 << 48) - 1


class Rng:
    """A small generator whose whole state is one integer below 2**48, so it survives JSON."""

    __slots__ = ("state",)

    def __init__(self, state: int) -> None:
        self.state = state & _MASK

    @classmethod
    def seeded(cls, seed: int, salt: int) -> Rng:
        rng = cls((seed * 0x9E3779B97F4A7C15 + salt * 0xD1B54A32D192ED03) ^ 0x5DEECE66D)
        for _ in range(4):
            rng.below(2)
        return rng

    def below(self, n: int) -> int:
        self.state = (self.state * 25214903917 + 11) & _MASK
        return (self.state >> 16) % n

    def between(self, low: int, high: int) -> int:
        return low + self.below(high - low + 1)


@dataclass(frozen=True, slots=True)
class World:
    blocks: bytes
    heights: tuple[int, ...]  # the highest ground block of every column, by x + SX * z
    sapling: tuple[int, int, int]
    spawn: tuple[int, int, int]
    lair: tuple[int, int, int]
    galls: tuple[int, ...]  # block indices


def _noise(rng: Rng, cell: int, reach: int = 1000) -> Callable[[int, int], float]:
    """Smooth value noise from 0 to 1 whose features are about `cell` blocks wide."""
    across = SX // cell + 2
    points = [rng.below(reach + 1) / reach for _ in range(across * across)]
    fade = [(t / cell) ** 2 * (3 - 2 * t / cell) for t in range(cell)]

    def at(x: int, z: int) -> float:
        i = x // cell + across * (z // cell)
        u, v = fade[x % cell], fade[z % cell]
        near = points[i] + (points[i + 1] - points[i]) * u
        far = points[i + across] + (points[i + across + 1] - points[i + across]) * u
        return near + (far - near) * v

    return at


def _ground(seed: int) -> list[int]:
    rng = Rng.seeded(seed, 1)
    broad, middle, fine = _noise(rng, 21), _noise(rng, 11), _noise(rng, 5)
    heights = []
    for z in range(SZ):
        for x in range(SX):
            h = 19.5 + 13 * broad(x, z) + 5 * middle(x, z) + 1.5 * fine(x, z)
            away = ((x - CX) ** 2 + (z - CZ) ** 2) ** 0.5
            if away < 13:  # a gentle clearing for the sapling
                pull = min(1.0, (13 - away) / 7)
                h += (28 - h) * pull
            heights.append(max(21, min(36, int(h))))
    return heights


def _columns(seed: int, heights: list[int], blocks: bytearray) -> None:
    rng = Rng.seeded(seed, 2)
    floor, roof, blight = _noise(rng, 9), _noise(rng, 8), _noise(rng, 4)
    bed, stone, dirt, rock, moss = (bytes([ID[n]]) for n in ("bedstone", "stone", "dirt", "rootrock", "moss"))
    seal, air, water = (
        bytes([ID["deeprock"]]) * (SEAL_HIGH - SEAL_LOW + 1),
        bytes([AIR]),
        bytes([ID["water"]]),
    )
    for z in range(SZ):
        for x in range(SX):
            i = x + ROW * z
            low = 2 + int(4 * floor(x, z))
            high = 13 - int(5 * roof(x, z))
            if high - low < 4 or x in (0, SX - 1) or z in (0, SZ - 1):
                under = rock * (SEAL_LOW - 1)
            else:
                under = rock * (low - 1) + moss + air * (high - low - 1) + rock * (SEAL_LOW - high)
            h = heights[i]
            away = ((x - CX) ** 2 + (z - CZ) ** 2) ** 0.5
            if h <= WATER_LEVEL:
                top = "sand"
            elif away < 5.5 + 5 * blight(x, z):
                top = "blight"
            else:
                top = "snow" if h >= SNOW_LINE else "grass"
            solid = bed + under + seal + stone * (h - SEAL_HIGH - 3) + dirt * 2 + bytes([ID[top]])
            wet = water * max(0, WATER_LEVEL - h)
            blocks[i::LAYER] = solid + wet + air * (SY - len(solid) - len(wet))


def _veins(rng: Rng, blocks: bytearray, ore: str, count: int, low: int, high: int, size: int) -> None:
    stone, new = ID["stone"], ID[ore]
    for _ in range(count):
        x, y, z = rng.between(2, SX - 3), rng.between(low, high), rng.between(2, SZ - 3)
        for _ in range(size):
            i = x + ROW * z + LAYER * y
            if blocks[i] == stone:
                blocks[i] = new
            axis, way = rng.below(3), rng.below(2) * 2 - 1
            x = min(SX - 2, max(1, x + way * (axis == 0)))
            y = min(high, max(low, y + way * (axis == 1)))
            z = min(SZ - 2, max(1, z + way * (axis == 2)))


def _caves(rng: Rng, blocks: bytearray, heights: list[int]) -> None:
    for _ in range(9):
        x, y, z = rng.between(5, SX - 6), rng.between(18, 27), rng.between(5, SZ - 6)
        dx, dz = rng.below(3) - 1, rng.below(3) - 1
        for _ in range(rng.between(35, 80)):
            r = rng.between(1, 2)
            for cz in range(z - r, z + r + 1):
                for cx in range(x - r, x + r + 1):
                    if not (0 < cx < SX - 1 and 0 < cz < SZ - 1):
                        continue
                    column = cx + ROW * cz
                    top = heights[column]
                    # Lakes keep their beds, and the clearing keeps its floor.
                    limit = top - 3 if top <= WATER_LEVEL + 1 else top
                    if abs(cx - CX) < 9 and abs(cz - CZ) < 9:
                        limit = min(limit, 24)
                    for cy in range(max(SEAL_HIGH + 2, y - r), min(limit, y + r + 1) + 1):
                        if (cx - x) ** 2 + (cy - y) ** 2 + (cz - z) ** 2 <= r * r + 1:
                            blocks[column + LAYER * cy] = AIR
            if rng.below(4) == 0:
                dx, dz = rng.below(3) - 1, rng.below(3) - 1
            x = min(SX - 5, max(4, x + dx))
            z = min(SZ - 5, max(4, z + dz))
            y = min(28, max(18, y + (rng.below(3) - 1)))


def _plants(rng: Rng, blocks: bytearray, heights: list[int]) -> None:
    woods, pale = _noise(rng, 13), _noise(rng, 16)
    grass, blight = ID["grass"], ID["blight"]
    trunks: list[tuple[int, int]] = []

    def free(x: int, z: int, ground: int) -> int:
        """Index of the open block on this column's ground, or 0."""
        i = x + ROW * z + LAYER * heights[x + ROW * z]
        return i + LAYER if blocks[i] == ground and blocks[i + LAYER] == AIR else 0

    for _ in range(420):
        x, z = rng.between(3, SX - 4), rng.between(3, SZ - 4)
        i = free(x, z, grass)
        if not i or woods(x, z) < 0.42 or any(abs(x - a) < 4 and abs(z - b) < 4 for a, b in trunks):
            continue
        trunks.append((x, z))
        is_pale = pale(x, z) > 0.55
        _tree(rng, blocks, x, heights[x + ROW * z] + 1, z, is_pale=is_pale)
    for _ in range(14):  # dead trunks stand where the blight has spread
        x, z = CX + rng.between(-9, 9), CZ + rng.between(-9, 9)
        i = free(x, z, blight)
        if (
            i
            and max(abs(x - CX), abs(z - CZ)) > 4
            and not any(abs(x - a) < 3 and abs(z - b) < 3 for a, b in trunks)
        ):
            trunks.append((x, z))
            for up in range(rng.between(2, 4)):
                blocks[i + LAYER * up] = ID["log"]
    for name, count in (("berry_bush", 70), ("flower_red", 90), ("flower_blue", 90), ("tall_grass", 500)):
        for _ in range(count):
            i = free(rng.between(1, SX - 2), rng.between(1, SZ - 2), grass)
            if i:
                blocks[i] = ID[name]


def _tree(rng: Rng, blocks: bytearray, x: int, y: int, z: int, *, is_pale: bool) -> None:
    log, leaves = (ID["pale_log"], ID["amber_leaves"]) if is_pale else (ID["log"], ID["leaves"])
    tall = rng.between(4, 6) + is_pale
    for cy in range(y + tall - 3, y + tall + 2):
        wide = 2 if cy < y + tall - 1 + (not is_pale) else 1
        for cz in range(z - wide, z + wide + 1):
            for cx in range(x - wide, x + wide + 1):
                corner = abs(cx - x) == wide and abs(cz - z) == wide
                i = cx + ROW * cz + LAYER * cy
                if blocks[i] == AIR and not (corner and (wide == 1 or rng.below(3))):
                    blocks[i] = leaves
    for cy in range(y, y + tall):
        blocks[x + ROW * z + LAYER * cy] = log


def _rootworld(rng: Rng, blocks: bytearray, sapling: tuple[int, int, int]) -> tuple[int, int, int]:
    """Opens the lair, hangs roots, lights the dark, and runs one long root from the sapling to the lair."""
    while True:
        lx, lz = rng.between(11, SX - 12), rng.between(11, SZ - 12)
        if 13 * 13 <= (lx - CX) ** 2 + (lz - CZ) ** 2 <= 20 * 20:
            break
    rock, moss, root = ID["rootrock"], ID["moss"], ID["root"]
    for z in range(lz - 9, lz + 10):
        for x in range(lx - 9, lx + 10):
            away = (x - lx) ** 2 + (z - lz) ** 2
            if away > 81:
                continue
            column = x + ROW * z
            for y in range(1, SEAL_LOW):
                inside = away + 3 * (y - 7) ** 2 <= 81 + 27 and 3 <= y <= 12
                if inside:
                    blocks[column + LAYER * y] = AIR
                elif y < 3:
                    blocks[column + LAYER * y] = moss if y == 2 else rock
    for _ in range(420):
        x, z = rng.between(1, SX - 2), rng.between(1, SZ - 2)
        column = x + ROW * z
        kind = rng.below(10)
        if kind < 5:  # a glowcap on the first moss from below
            for y in range(1, SEAL_LOW - 1):
                i = column + LAYER * y
                if blocks[i] == moss and blocks[i + LAYER] == AIR:
                    blocks[i + LAYER] = ID["glowcap"]
                    break
        elif kind < 9:  # a root hanging from the roof
            for y in range(SEAL_LOW - 1, 3, -1):
                i = column + LAYER * y
                if blocks[i] == AIR and blocks[i + LAYER] != AIR:
                    for down in range(rng.between(1, 3)):
                        if blocks[i - LAYER * (down + 1)] == AIR:
                            blocks[i - LAYER * down] = root
                    break
        elif (x - lx) ** 2 + (z - lz) ** 2 > 100:
            _pool(rng, blocks, x, z)
    x, y, z = sapling[0], sapling[1] - 1, sapling[2]
    while y >= SEAL_LOW - 1 or (x, z) != (lx, lz):
        blocks[x + ROW * z + LAYER * y] = root
        flat = abs(x - lx) + abs(z - lz)
        # Go down when there is more depth than distance left to cover, and sideways otherwise.
        if y >= SEAL_LOW and (flat == 0 or rng.below(flat + y - SEAL_LOW + 1) >= flat):
            y -= 1
        elif x != lx and (z == lz or rng.below(2)):
            x += 1 if lx > x else -1
        elif z != lz:
            z += 1 if lz > z else -1
        else:
            y -= 1
    for y in range(3, SEAL_LOW):
        blocks[lx + ROW * lz + LAYER * y] = ID["heartroot"] if 5 <= y <= 7 else root
    return lx, 6, lz


def _galls(rng: Rng, blocks: bytearray, lair: tuple[int, int, int]) -> tuple[int, ...]:
    """One gall in each quarter of the Rootworld, standing on open ground. They feed the worm."""
    found = []
    for east, south in ((0, 0), (1, 0), (0, 1), (1, 1)):
        while True:
            x, z = rng.between(5, CX - 6) + east * CX, rng.between(5, CZ - 6) + south * CZ
            column = x + ROW * z
            floor = next((y for y in range(2, 8) if blocks[column + LAYER * (y + 1)] == AIR), 0)
            solid = blocks[column + LAYER * floor] in (ID["moss"], ID["rootrock"])
            if floor and solid and (x - lair[0]) ** 2 + (z - lair[2]) ** 2 > 12 * 12:
                break
        found.append(column + LAYER * (floor + 1))
        blocks[found[-1]] = ID["gall"]
    return tuple(found)


def _pool(rng: Rng, blocks: bytearray, x: int, z: int) -> None:
    moss, level = ID["moss"], 2
    for _ in range(rng.between(5, 14)):
        column = x + ROW * z
        for y in range(level, 6):
            i = column + LAYER * y
            if blocks[i] == moss and blocks[i + LAYER] == AIR:
                sides = (i - 1, i + 1, i - ROW, i + ROW)
                if all(blocks[s] != AIR for s in sides):
                    blocks[i] = ID["ember"]
                break
        if rng.below(2):
            x = min(SX - 3, max(2, x + rng.below(3) - 1))
        else:
            z = min(SZ - 3, max(2, z + rng.below(3) - 1))


@lru_cache(maxsize=16)
def generate(seed: int) -> World:
    heights = _ground(seed)
    blocks = bytearray(VOLUME)
    _columns(seed, heights, blocks)
    rng = Rng.seeded(seed, 3)
    _veins(rng, blocks, "coal_ore", 60, 17, 30, 6)
    _veins(rng, blocks, "iron_ore", 20, SEAL_HIGH + 1, 23, 4)
    _caves(rng, blocks, heights)
    _plants(rng, blocks, heights)
    ground = heights[CX + ROW * CZ]
    sapling = (CX, ground + 1, CZ)
    lair = _rootworld(rng, blocks, sapling)
    galls = _galls(rng, blocks, lair)
    blocks[CX + ROW * CZ + LAYER * (ground + 1)] = ID["sapling"]
    sx, sz = CX + 2, CZ + 1
    spawn = (sx, heights[sx + ROW * sz] + 1, sz)
    for up in range(3):
        blocks[sx + ROW * sz + LAYER * (spawn[1] + up)] = AIR
    return World(bytes(blocks), tuple(heights), sapling, spawn, lair, galls)
