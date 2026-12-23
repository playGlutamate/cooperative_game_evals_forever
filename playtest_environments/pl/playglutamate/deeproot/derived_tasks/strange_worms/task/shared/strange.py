"""Fights with worms that have habits of their own, on Deeproot's engine, by a fighter who follows numbers.

A `Worm` is what a learner cannot see. `Tactics` are the numbers that it may choose. `fight` plays one fight.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, fields

from deeproot.blocks import AIR, EMBER, LAYER, ROW, SOLID
from deeproot.engine import _COIL, Boss, Game, Mob, Player

PHASES = ("circle", "charge", "rest")
ARENAS = 12  # lairs of as many worlds
LONGEST = 400  # steps after which nobody has won


@dataclass(frozen=True, slots=True)
class Worm:
    """The habits of one worm. Lists have one entry for each phase."""

    health: int
    lasts: tuple[int, int, int]  # steps, give or take 3
    soft: tuple[float, float, float]  # the share of a blow that gets through
    stings: tuple[int, int, int]  # health that a blow at the hard shell costs the one who strikes
    reach: tuple[int, int, int]  # it bites whoever is within so many blocks of its head
    bite: int  # health that a bite costs, once in 7 steps

    @classmethod
    def random(cls, rng: random.Random) -> Worm:
        """One phase is soft, one half soft and one hard, in any order. All else is drawn by itself."""
        soft = [1.0, 0.35, 0.0]
        rng.shuffle(soft)
        return cls(
            health=rng.randint(40, 70),
            lasts=(rng.randint(10, 30), rng.randint(8, 20), rng.randint(8, 24)),
            soft=(soft[0], soft[1], soft[2]),
            stings=tuple(0 if s == 1 else rng.randint(1, 2) for s in soft),  # type: ignore[arg-type]
            reach=(rng.randint(0, 4), rng.randint(1, 4), rng.randint(0, 3)),
            bite=rng.randint(1, 3),
        )


@dataclass(frozen=True, slots=True)
class Tactics:
    """For each phase: how far from the head to stay, and whether to strike when the head is in reach."""

    circle_distance: float = 4
    charge_distance: float = 4
    rest_distance: float = 4
    circle_strike: float = 0.5
    charge_strike: float = 0.5
    rest_strike: float = 0.5

    @classmethod
    def read(cls, data: object) -> Tactics:
        """Raises ValueError for anything but six numbers in their ranges. Above 0.5 means to strike."""
        names = [f.name for f in fields(cls)]
        if not isinstance(data, dict) or set(data) != set(names):
            raise ValueError(f"tactics need exactly these numbers: {', '.join(names)}")
        found = {}
        for name in names:
            value = data[name]
            if type(value) not in (int, float) or not 0 <= value <= (10 if name.endswith("distance") else 1):
                raise ValueError(f"{name} is not a number in its range")
            found[name] = float(value)
        return cls(**found)

    def to_json(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Outcome:
    won: bool
    steps: int
    broken_off: bool  # `most` steps were over before the fight was


class StrangeGame(Game):
    """The engine, with a worm that has its own habits. Nothing else lives here, and nobody gets hungry."""

    worm: Worm

    def ready(self, worm: Worm, luck: random.Random) -> None:
        lx, _, lz = self.world.lair
        self.worm, self.luck = worm, luck
        self.mobs.clear()
        p = self.players[0]
        while True:
            x, z = lx + luck.randint(-7, 7), lz + luck.randint(-7, 7)
            if max(abs(x - lx), abs(z - lz)) >= 5 and self._open(x, 3, z) and self._open(x, 4, z):
                break
        p.x, p.y, p.z = x, 3, z
        p.worn, p.inventory = ["iron_helm", "iron_plate", "iron_boots"], {"iron_sword": 1}
        coil = [(lx + dx, 3, lz + dz) for dx, dz in _COIL[:8]]
        first = luck.randrange(3)
        self.boss = Boss(PHASES[first], luck.randint(3, worm.lasts[first]), coil[0], coil)
        for number, spot in enumerate(coil):
            self._add("gnaw_segment" if number else "gnaw", *spot)
        self.head: Mob = self.mobs[0]
        self.head.health = worm.health

    def _tick(self) -> None:
        self.step_count += 1
        boss = self.boss
        assert boss is not None
        p, head, worm = self.players[0], self.head, self.worm
        if self.step_count >= boss.until:
            turn = (PHASES.index(boss.phase) + 1) % 3
            lasts = max(4, worm.lasts[turn] + self.luck.randint(-3, 3))
            boss.phase, boss.until, boss.aim = PHASES[turn], self.step_count + lasts, (p.x, p.y, p.z)
        phase = PHASES.index(boss.phase)
        if phase == 0 and self.step_count % 2:
            angle = (self.step_count // 6 + self.head.id) % 8
            dx, dz = ((4, 0), (3, 3), (0, 4), (-3, 3), (-4, 0), (-3, -3), (0, -4), (3, -3))[angle]
            self._slither(boss, head, self.mobs, (p.x + dx, 4, p.z + dz))
        elif phase == 1 and self.step_count % 3:
            self._slither(boss, head, self.mobs, (p.x, p.y, p.z) if self.step_count % 4 == 0 else boss.aim)
        away = max(abs(head.x - p.x), abs(head.z - p.z))
        if away <= worm.reach[phase] and self.step_count >= head.ready:
            head.ready = self.step_count + 7
            self._hurt(p, worm.bite + 3, "gnaw")
        for m in self.mobs:
            m.act = "stunned" if phase == 2 else boss.phase

    def _wound_boss(self, p: Player, m: Mob, damage: int) -> None:
        assert self.boss is not None
        phase = PHASES.index(self.boss.phase)
        self.head.health = max(0, self.head.health - round(damage * self.worm.soft[phase]))
        if self.worm.stings[phase]:
            self._hurt(p, self.worm.stings[phase], "shell", armour=False)


def _toward(game: StrangeGame, wanted: float) -> dict[str, str]:
    """The step that brings the distance to the head nearest to the wanted one."""
    p, head = game.players[0], game.head
    best, chosen = abs(max(abs(p.x - head.x), abs(p.z - head.z)) - wanted), ""
    for way, dx, dz in (("north", 0, -1), ("east", 1, 0), ("south", 0, 1), ("west", -1, 0)):
        x, y, z = p.x + dx, p.y, p.z + dz
        if not game._open(x, y, z):
            y += 1
        below = game.blocks[x + ROW * z + LAYER * (y - 1)]
        if not (game._open(x, y, z) and game._open(x, y + 1, z)) or below == EMBER:
            continue
        if below == AIR and not SOLID[game.blocks[x + ROW * z + LAYER * (y - 2)]]:
            continue
        flat = max(abs(x - head.x), abs(z - head.z))
        off = abs(flat - wanted) + 0.01 * (abs(x - head.x) + abs(z - head.z)) * (1 if flat > wanted else -1)
        if off < best - 1e-9:
            best, chosen = off, way
    return {"dir": chosen} if chosen else {}


def fight(worm: Worm, tactics: Tactics, luck: int, most: int = LONGEST) -> Outcome:
    """One fight. `luck` decides the arena, the places and the timing. It is broken off after `most` steps."""
    rng = random.Random(luck)
    game = StrangeGame(rng.randrange(ARENAS))
    game.ready(worm, rng)
    p, head = game.players[0], game.head
    distance = (tactics.circle_distance, tactics.charge_distance, tactics.rest_distance)
    strikes = (tactics.circle_strike > 0.5, tactics.charge_strike > 0.5, tactics.rest_strike > 0.5)
    limit = min(most, LONGEST)
    while game.step_count < limit and p.health and head.health:
        assert game.boss is not None
        phase = PHASES.index(game.boss.phase)
        near = (p.x - head.x) ** 2 + (p.z - head.z) ** 2 + (head.y - p.y - 1) ** 2 <= 7
        if strikes[phase] and near and game.step_count >= p.ready:
            game.step("attack", {"id": head.id})
        elif way := _toward(game, distance[phase]):
            game.step("move", way)
        else:
            game.step("wait")
    over = not p.health or not head.health or game.step_count >= LONGEST
    return Outcome(head.health == 0, game.step_count, not over)


__all__ = ["LONGEST", "PHASES", "Outcome", "StrangeGame", "Tactics", "Worm", "fight"]
