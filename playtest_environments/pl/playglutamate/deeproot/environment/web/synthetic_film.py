"""Write a SYNTHETIC film: a scripted walk through every milestone, for building the player.

No game rules run here and no bot plays. The world, the walk, the fights and the ending are choreographed, and
the film says so with `"synthetic": true`, which makes the player show a badge. Same seed, same bytes.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import random
from collections.abc import Callable, Iterator
from itertools import groupby
from pathlib import Path
from typing import Any

Cell = tuple[int, int, int]

X, Y, Z = 64, 40, 64
SEA = 15
DAY_STEPS = 620
PALETTE = [
    *("air", "bedstone", "stone", "dirt", "grass", "sand", "water", "log", "leaves", "plank", "workbench"),
    *("furnace", "torch", "sapling", "tall_grass", "flower_blue", "coal_ore", "iron_ore", "deeprock"),
    *("rootrock", "root", "moss", "glowcap", "ember", "heartwood", "blossom"),
]
ID = {name: index for index, name in enumerate(PALETTE)}
OPEN = {ID[n] for n in ("air", "torch", "sapling", "tall_grass", "flower_blue", "glowcap")}


class Noise:
    """Smooth value noise in two or three dimensions."""

    def __init__(self, seed: int) -> None:
        rng = random.Random(seed)
        self.table = [rng.random() for _ in range(4096)]

    def at(self, x: float, y: float, z: float = 0.0) -> float:
        x0, y0, z0 = math.floor(x), math.floor(y), math.floor(z)
        ease = [(t * t * (3 - 2 * t)) for t in (x - x0, y - y0, z - z0)]
        total = 0.0
        for corner in range(8):
            bits = (corner & 1, corner >> 1 & 1, corner >> 2)
            weight = math.prod(e if b else 1 - e for e, b in zip(ease, bits, strict=True))
            if weight:
                key = (x0 + bits[0]) * 73 + (y0 + bits[1]) * 1031 + (z0 + bits[2]) * 389
                total += weight * self.table[key % 4096]
        return total

    def layered(self, x: float, y: float) -> float:
        return (self.at(x, y) * 4 + self.at(x * 2 + 9, y * 2) * 2 + self.at(x * 4, y * 4 + 5)) / 7


class Scene:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.noise = Noise(seed)
        self.world = bytearray(X * Y * Z)
        self.frames: list[dict[str, Any]] = []
        self.step = 0
        self.day = 0.27
        self.pos: Cell = (0, 0, 0)
        self.yaw = 180.0
        self.pitch = 0.0
        self.health, self.food = 20, 20
        self.held = ""
        self.inventory: dict[str, int] = {}
        self.sent: dict[str, int] | None = None
        self.mobs: dict[int, dict[str, Any]] = {}
        self.pending: dict[Cell, int] = {}
        self.events: list[dict[str, Any]] = []
        self.milestones: list[str] = []
        self.script: Callable[[], None] = lambda: None
        self.next_mob = 1

    # The world.

    def get(self, x: int, y: int, z: int) -> int:
        if not (0 <= x < X and 0 <= y < Y and 0 <= z < Z):
            return ID["bedstone"]
        return self.world[(y * Z + z) * X + x]

    def put(self, x: int, y: int, z: int, name: str) -> None:
        if 0 <= x < X and 0 <= y < Y and 0 <= z < Z:
            self.world[(y * Z + z) * X + x] = ID[name]

    def change(self, cell: Cell, name: str) -> None:
        if all(0 <= c < s for c, s in zip(cell, (X, Y, Z), strict=True)) and self.get(*cell) != ID[name]:
            self.put(*cell, name)
            self.pending[cell] = ID[name]

    def height(self, x: int, z: int) -> int:
        rough = self.noise.layered(x / 19, z / 19)
        ridge = max(0.0, 1 - math.hypot(x - 52, z - 14) / 20) * 13
        lake = max(0.0, 1 - math.hypot(x - 14, z - 47) / 15) * 11
        glade = max(0.0, 1 - math.hypot(x - 32, z - 34) / 18)
        level = 12.5 + rough * 9 + ridge - lake
        level += (18 - level) * min(1.0, glade * 2.2)
        return max(9, min(Y - 9, round(level)))

    def ground(self, x: int, z: int) -> int:
        """The lowest free cell above the ground, under any tree."""
        skip = {ID[n] for n in ("log", "leaves", "heartwood", "blossom", "water")} | OPEN
        return next(y + 1 for y in range(Y - 1, -1, -1) if self.get(x, y, z) not in skip)

    def generate(self) -> None:
        for z in range(Z):
            for x in range(X):
                top = self.height(x, z)
                for y in range(max(top, SEA) + 1):
                    self.put(x, y, z, self.natural(x, y, z, top))
        self.carve_rootworld()
        self.grow_forest()
        self.put(32, self.ground(32, 34), 34, "sapling")

    def natural(self, x: int, y: int, z: int, top: int) -> str:
        if y == 0:
            return "bedstone"
        if y > top:
            return "water"
        if y == top:
            if top <= SEA:
                return "sand"
            return "stone" if top > 26 else "grass"
        if y > top - 3:
            return "sand" if top <= SEA else "dirt"
        tunnel = abs(self.noise.at(x / 9, y / 6, z / 9) - 0.5) + abs(
            self.noise.at(x / 11 + 40, y / 7, z / 11) - 0.5
        )
        if tunnel < 0.075 and 9 < y < top - 3 and top > SEA + 1:
            return "air"
        if y < 9:
            return "rootrock"
        roll = self.rng.random()
        for chance, name in (
            (0.012, "iron_ore"),
            (0.034, "coal_ore"),
        ):
            if roll < chance:
                return name
        return "stone"

    def carve_rootworld(self) -> None:
        """One wide cave under everything, with sap pools, glowing caps and hanging roots."""
        for z in range(1, Z - 1):
            for x in range(1, X - 1):
                wide = (
                    1 - math.hypot(x - 32, z - 30) / 31 + (self.noise.layered(x / 7, z / 7 + 30) - 0.5) * 0.7
                )
                if wide < 0.05:
                    continue
                roof = 4 + min(5, round(wide * 9))
                for y in range(2, roof):
                    self.put(x, y, z, "air")
                if self.noise.at(x / 6 + 70, z / 6) < 0.27:
                    self.put(x, 1, z, "ember")
                    continue
                self.put(x, 1, z, "moss" if self.noise.at(x / 5, z / 5 + 90) > 0.68 else "rootrock")
                roll = self.rng.random()
                if roll < 0.045:
                    self.put(x, 2, z, "glowcap")
                elif roll < 0.075:
                    for y in range(roof - 1, roof - 1 - self.rng.randint(1, 3), -1):
                        self.put(x, max(4, y), z, "root")
                elif roll < 0.085:
                    for y in range(2, roof):
                        self.put(x, y, z, "root")

    def grow_forest(self) -> None:
        spots: list[tuple[int, int]] = []
        for _ in range(900):
            x, z = self.rng.randrange(3, X - 3), self.rng.randrange(3, Z - 3)
            y = self.ground(x, z)
            free = all(math.hypot(x - a, z - b) > 4.6 for a, b in spots)
            if not free or math.hypot(x - 32, z - 34) < 8 or self.get(x, y - 1, z) != ID["grass"]:
                continue
            if self.noise.at(x / 11, z / 11 + 200) < 0.4:
                continue
            spots.append((x, z))
            tall = self.rng.randint(5, 8)
            for dy in range(tall - 2, tall + 3):
                wide = (2.4, 2.9, 2.6, 2.0, 1.2)[dy - tall + 2]
                for dx in range(-3, 4):
                    for dz in range(-3, 4):
                        if math.hypot(dx, dz) <= wide - self.rng.random() * 0.5 and not self.get(
                            x + dx, y + dy, z + dz
                        ):
                            self.put(x + dx, y + dy, z + dz, "leaves")
            for dy in range(tall):
                self.put(x, y + dy, z, "log")
        for z in range(Z):
            for x in range(X):
                y = self.ground(x, z)
                if y < Y and self.get(x, y - 1, z) == ID["grass"] and not self.get(x, y, z):
                    roll = self.rng.random()
                    if roll < 0.07:
                        self.put(x, y, z, "tall_grass")
                    elif roll < 0.085:
                        self.put(x, y, z, "flower_blue")

    # The film.

    def frame(self, act: str = "idle", target: Cell | None = None) -> None:
        self.script()
        x, y, z = self.pos
        player: dict[str, Any] = {
            "pos": [x + 0.5, y, z + 0.5],
            "yaw": round((180 - self.yaw) % 360, 1),
            "pitch": round(self.pitch, 1),
            "health": self.health,
            "food": self.food,
            "held": self.held,
            "act": act,
        }
        if target:
            player["target"] = list(target)
        frame: dict[str, Any] = {
            "step": self.step,
            "day": round(self.day % 1, 5),
            "player": player,
            "mobs": [{k: self.export(k, v) for k, v in m.items()} for m in self.mobs.values()],
            "set": [[*cell, block] for cell, block in self.pending.items()],
            "events": self.events,
        }
        if self.inventory != self.sent:
            frame["inventory"] = self.sent = {k: v for k, v in self.inventory.items() if v}
        self.frames.append(frame)
        self.pending, self.events = {}, []
        self.step += 1
        self.day += 1 / DAY_STEPS

    @staticmethod
    def export(key: str, value: Any) -> Any:
        """Yaw is kept as an angle from +z here, and written as the contract has it: clockwise from north."""
        if key == "yaw":
            return round((180 - value) % 360, 1)
        return [round(c, 2) for c in value] if key == "pos" else value

    def wait(self, count: int, act: str = "idle") -> None:
        for _ in range(count):
            self.frame(act)

    def event(self, kind: str, name: str) -> None:
        self.events.append({"kind": kind, "name": name})
        if kind == "milestone":
            self.milestones.append(name)

    def gain(self, name: str, count: int = 1) -> None:
        self.inventory[name] = self.inventory.get(name, 0) + count

    def face(self, x: float, y: float, z: float) -> None:
        dx, dy, dz = x - self.pos[0], y - self.pos[1] - 1, z - self.pos[2]
        if dx or dz:
            self.yaw = math.degrees(math.atan2(dx, dz)) % 360
        self.pitch = max(-80.0, min(80.0, math.degrees(math.atan2(dy, math.hypot(dx, dz)))))

    def stands(self, x: int, y: int, z: int) -> bool:
        inside = 0 <= x < X and 1 <= y < Y - 1 and 0 <= z < Z
        return (
            inside
            and self.get(x, y, z) in OPEN
            and self.get(x, y + 1, z) in OPEN
            and self.get(x, y - 1, z) not in OPEN | {ID["water"], ID["ember"]}
        )

    def neighbours(self, cell: Cell) -> Iterator[Cell]:
        x, y, z = cell
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (1, 0, -1, -2, -3):
                if self.stands(x + dx, y + dy, z + dz):
                    clear = range(y, y + 3) if dy > 0 else range(y + dy, y + 2)
                    column = (x, z) if dy > 0 else (x + dx, z + dz)
                    if all(self.get(column[0], h, column[1]) in OPEN for h in clear):
                        yield x + dx, y + dy, z + dz
                    break

    def route(self, start: Cell, goal: Cell, near: float = 0.0) -> list[Cell]:
        queue: list[tuple[float, float, Cell]] = [(0, 0, start)]
        came: dict[Cell, Cell | None] = {start: None}
        cost = {start: 0.0}
        while queue:
            _, spent, cell = heapq.heappop(queue)
            if math.dist(cell, goal) <= near:
                path = [cell]
                while (before := came[path[-1]]) is not None:
                    path.append(before)
                return path[-2::-1]
            for other in self.neighbours(cell):
                total = spent + 1 + abs(other[1] - cell[1]) * 0.3
                if total < cost.get(other, math.inf):
                    cost[other], came[other] = total, cell
                    heapq.heappush(queue, (total + math.dist(other, goal), total, other))
        raise ValueError(f"no way from {start} to {goal}")

    def walk(self, goal: Cell, near: float = 0.0) -> None:
        for cell in self.route(self.pos, goal, near):
            self.face(cell[0], self.pos[1] + 1, cell[2])
            self.pos = cell
            self.frame("move")

    def mine(self, cell: Cell, steps: int = 4, loot: str = "") -> None:
        block = PALETTE[self.get(*cell)]
        self.face(*cell)
        for _ in range(steps):
            self.frame("mine", cell)
        self.change(cell, "air")
        self.gain(loot or block)
        self.frame("mine", cell)

    def place(self, cell: Cell, name: str) -> None:
        self.face(*cell)
        self.change(cell, name)
        self.events.append({"kind": "place", "name": name})
        self.frame("place", cell)

    def spawn(self, kind: str, pos: Cell, health: int) -> int:
        number = self.next_mob
        self.next_mob += 1
        self.mobs[number] = {
            "id": number,
            "kind": kind,
            "pos": [pos[0] + 0.5, float(pos[1]), pos[2] + 0.5],
            "yaw": 0.0,
            "health": health,
            "act": "idle",
        }
        return number

    def chase(self) -> None:
        """Every creature takes a slow step toward the player and stops within reach."""
        for mob in self.mobs.values():
            if mob["act"] in ("dead", "hurt"):
                continue
            x, y, z = mob["pos"]
            dx, dz = self.pos[0] + 0.5 - x, self.pos[2] + 0.5 - z
            far = math.hypot(dx, dz)
            mob["yaw"] = round(math.degrees(math.atan2(dx, dz)) % 360, 1)
            mob["act"] = "attack" if far < 1.6 else "walk"
            if far < 1.6:
                continue
            nx, nz = x + dx / far * 0.45, z + dz / far * 0.45
            ny = next(
                (h for h in (round(y), round(y) + 1, round(y) - 1) if self.stands(int(nx), h, int(nz))), None
            )
            if ny is None:
                mob["act"] = "idle"
            else:
                mob["pos"] = [nx, float(ny), nz]

    def fight(self, number: int, blow: int, *, knock: float = 0.7) -> None:
        mob = self.mobs[number]
        while mob["health"] > 0:
            self.face(mob["pos"][0] - 0.5, mob["pos"][1] + 1, mob["pos"][2] - 0.5)
            self.frame("attack")
            mob["health"] = max(0, mob["health"] - blow)
            mob["act"] = "hurt"
            away = math.radians(self.yaw)
            x, y, z = mob["pos"]
            nx, nz = x + math.sin(away) * knock, z + math.cos(away) * knock
            if self.stands(int(nx), int(y), int(nz)):
                mob["pos"] = [nx, y, nz]
            self.frame("attack")
            mob["act"] = "walk"
            self.wait(2)
        mob["act"] = "dead"
        self.events.append({"kind": "kill", "mob": mob["kind"]})
        self.wait(4)
        del self.mobs[number]

    # The story, one scene per milestone.

    def play(self) -> None:
        self.generate()
        glade = self.ground(32, 34)
        self.pos = (34, self.ground(34, 36), 36)
        self.face(32, glade, 34)
        self.wait(18)
        self.gather_wood()
        self.workbench()
        self.stone_tools()
        self.first_night()
        self.descend()
        self.boss()
        self.bloom(glade)

    def trees(self) -> list[Cell]:
        found = []
        for z in range(Z):
            for x in range(X):
                y = self.ground(x, z)
                if y < Y - 1 and self.get(x, y, z) == ID["log"]:
                    found.append((x, y, z))
        return sorted(found, key=lambda c: math.dist(c, self.pos))

    def gather_wood(self) -> None:
        for number, (x, y, z) in enumerate(self.trees()[:3]):
            self.walk((x, y, z), near=1.5)
            top = y
            while self.get(x, top, z) == ID["log"]:
                self.mine((x, top, z), 4 if number == 0 else 2)
                top += 1
                if number == 0 and top == y + 1:
                    self.event("milestone", "wood")
            crown = [
                (x + dx, top + dy, z + dz)
                for dy in range(3, -5, -1)
                for dx in range(-3, 4)
                for dz in range(-3, 4)
                if self.get(x + dx, top + dy, z + dz) == ID["leaves"]
            ]
            for start in range(0, len(crown), 7):
                for cell in crown[start : start + 7]:
                    self.change(cell, "air")
                self.frame()
            self.gain("berry", 1)

    def workbench(self) -> None:
        self.walk((35, self.ground(35, 32), 32), near=1.0)
        self.inventory["log"] -= 4
        self.gain("plank", 40)
        self.wait(4, "craft")
        x, z = 36, 31
        self.place((x, self.ground(x, z), z), "workbench")
        self.event("milestone", "workbench")
        self.wait(6, "craft")
        self.held = "wood_pick"
        self.gain("wood_pick")
        self.wait(4, "craft")

    def stone_tools(self) -> None:
        for y in range(self.ground(47, 18) + 4, 12, -1):
            try:
                self.walk((47, y, 18), near=1.5)
                break
            except ValueError:
                continue
        x, y, z = self.pos
        for cell in ((x, y - 1, z - 1), (x + 1, y - 1, z), (x, y - 2, z - 1), (x + 1, y - 2, z)):
            if self.get(*cell) not in OPEN:
                self.mine(cell, 5, "stone")
        self.gain("stone", 14)
        self.held = "stone_pick"
        self.gain("stone_pick")
        self.gain("stone_sword")
        self.event("milestone", "stone_tools")
        self.wait(8, "craft")

    def first_night(self) -> None:
        self.walk((38, self.ground(38, 37), 37), near=1.0)
        self.held = "plank"
        bx, bz, floor = 39, 38, self.ground(39, 38)
        self.pos = (bx, floor, bz)
        ring = [
            (bx + dx, bz + dz) for dx in range(-2, 3) for dz in range(-2, 3) if max(abs(dx), abs(dz)) == 2
        ]
        ring.sort(key=lambda c: math.atan2(c[1] - bz, c[0] - bx))
        for y in range(floor, floor + 3):
            for x, z in ring:
                if (x, z) == (bx - 2, bz) and y < floor + 2:
                    continue
                corner = abs(x - bx) == abs(z - bz)
                if self.get(x, y, z) in OPEN:
                    self.place((x, y, z), "log" if corner else "plank")
        self.held = "torch"
        for cell in ((bx - 3, bz - 2), (bx - 3, bz + 2), (bx + 1, bz + 1)):
            self.place((cell[0], self.ground(*cell), cell[1]), "torch")
        self.held = "plank"
        for x in range(bx - 2, bx + 3):
            for z in range(bz - 2, bz + 3):
                self.change((x, floor + 3, z), "plank")
            self.frame("place")
        self.held = "stone_sword"
        self.walk((bx - 4, self.ground(bx - 4, bz), bz), near=1.0)
        while self.day < 0.86:
            self.yaw = (self.yaw + 9) % 360
            self.pitch = 0
            self.frame()
        self.script = self.chase
        foes = []
        for x, z in ((27, 44), (25, 30), (36, 48)):
            foes.append(self.spawn("husk", (x, self.ground(x, z), z), 20))
        self.wait(6)
        for number in foes:
            for _ in range(60):
                if (
                    math.dist(self.mobs[number]["pos"], (self.pos[0] + 0.5, self.pos[1], self.pos[2] + 0.5))
                    < 1.9
                ):
                    break
                self.face(
                    self.mobs[number]["pos"][0], self.mobs[number]["pos"][1] + 1, self.mobs[number]["pos"][2]
                )
                self.frame()
            if number == foes[1]:
                self.health -= 5
                self.events.append({"kind": "hurt", "by": "husk"})
                self.frame("hurt")
            self.fight(number, 7)
        self.mobs.clear()
        self.script = lambda: None
        self.walk((bx, floor, bz), near=1.0)
        while self.day < 1.27:
            self.day += 0.004
            self.frame()
        self.health, self.food = 20, 14
        self.event("milestone", "first_night")
        self.wait(6)

    def descend(self) -> None:
        """A stair from the hill to the Rootworld, with torches, iron on the way and armour at the bottom."""
        self.held = "stone_pick"
        start = (45, 22)
        self.walk((start[0], self.ground(*start), start[1]), near=1.0)
        x, y, z = self.pos
        level = 0
        while y > 2:
            nx, nz = x - 1, z
            if level and level % 9 == 0:
                nx, nz = x, z + 1
            y -= 1
            for cell in ((nx, y + 2, nz), (nx, y + 1, nz), (nx, y, nz)):
                if self.get(*cell) not in OPEN:
                    self.mine(cell, 2, "stone")
            for wet in ((nx, y - 1, nz), (nx + 1, y, nz), (nx - 1, y, nz)):
                if self.get(*wet) in (ID["water"], ID["ember"]):
                    self.change(wet, "stone")
            if self.get(nx, y - 1, nz) in OPEN:
                self.change((nx, y - 1, nz), "stone")
            self.yaw, self.pitch = 270.0, -25.0
            x, z = nx, nz
            self.pos = (x, y, z)
            self.frame("move")
            level += 1
            if level % 4 == 2:
                self.change((x + 1, y + 1, z), "torch")
                self.frame("place")
            if level == 6:
                self.iron((x, y, z))
            if y == 6:
                self.event("milestone", "rootworld")
        self.wait(5)

    def iron(self, at: Cell) -> None:
        x, y, z = at
        vein = [(x, y, z + 1), (x, y + 1, z + 1), (x, y, z + 2), (x, y + 1, z + 2), (x, y + 1, z + 3)]
        for cell in vein:
            self.put(*cell, "iron_ore")
        self.frames[0]["_vein"] = vein
        for number, cell in enumerate(vein):
            self.mine(cell, 5)
            if number == 0:
                self.event("milestone", "iron")
        self.gain("iron_ore", 9)
        self.place((x, y, z + 2), "furnace")
        self.wait(12, "craft")
        self.held = "iron_sword"
        self.gain("iron_sword")
        self.gain("iron_plate")
        self.event("milestone", "armour")
        self.wait(10, "craft")
        self.held = "stone_pick"

    def boss(self) -> None:
        """The Gnaw circles, charges and lies stunned until it falls. Its body follows the head's track."""
        self.held = "iron_sword"
        self.walk((30, 2, 27), near=5.0)
        head = self.spawn("gnaw", (30, 2, 24), 110)
        body = [head] + [self.spawn("gnaw_segment", (30, 2, 24), 110) for _ in range(7)]
        self.events.append({"kind": "boss", "phase": "wake"})
        track = [(30.5 - 0.5 * i, 2.0, 18.0) for i in range(40)]
        turn = 0
        while self.mobs[head]["health"] > 0:
            beat, angle = turn % 48, turn * 0.16
            phase = "circle" if beat < 26 else "charge" if beat < 32 else "stunned"
            px, pz = self.pos[0] + 0.5, self.pos[2] + 0.5
            x, y, z = track[0]
            if phase == "circle":
                height = 3.2 + math.sin(angle * 2) * 1.2
                goal = (px + math.sin(angle) * 5.5, height, pz + math.cos(angle) * 5.5)
            else:
                goal = (px, 2.0, pz)
            dx, dy, dz = goal[0] - x, goal[1] - y, goal[2] - z
            far = math.sqrt(dx * dx + dy * dy + dz * dz)
            if phase != "stunned" and far > (1.9 if phase == "charge" else 0.2):
                pace = min(1.0, 0.9 / far)
                for part in (pace / 2, pace):
                    track.insert(0, (x + dx * part, y + dy * part, z + dz * part))
            for number, mob in enumerate(body):
                place, ahead = track[number * 2 + (number > 0)], track[max(0, number * 2 - 2)]
                if number == 0:
                    place, ahead = track[0], (px, 0.0, pz) if phase != "circle" else goal
                self.mobs[mob] |= {"pos": list(place), "act": phase}
                if math.dist(place, ahead) > 0.05:
                    self.mobs[mob]["yaw"] = math.degrees(math.atan2(ahead[0] - place[0], ahead[2] - place[2]))
            self.face(track[0][0] - 0.5, track[0][1] + 1, track[0][2] - 0.5)
            act = "idle"
            if phase == "stunned" and beat % 4 in (0, 1):
                act = "attack"
                if beat % 4 == 1:
                    self.mobs[head]["health"] -= 10
                    self.events.append({"kind": "boss", "phase": "wounded"})
            if beat == 31:
                act = "hurt"
                self.health -= 3
                self.events.append({"kind": "hurt", "by": "gnaw"})
            self.frame(act)
            del track[60:]
            turn += 1
        self.mobs.clear()
        self.events.append({"kind": "kill", "mob": "gnaw"})
        self.event("milestone", "boss_down")
        self.wait(16)
        self.gain("heartseed")
        self.held = "heartseed"
        self.wait(6)

    def bloom(self, glade: int) -> None:
        self.walk((34, self.ground(34, 36), 36), near=1.0)
        while not 0.655 < self.day % 1 < 0.68:
            self.day += 0.003
            self.frame()
        self.face(32, glade, 34)
        self.wait(8, "plant")
        self.events.append({"kind": "grow"})
        cells = self.great_tree(32, glade, 34)
        pace = 9
        for start in range(0, len(cells), pace * 2):
            for cell, name in cells[start : start + pace * 2]:
                if self.get(*cell) in OPEN | {ID["leaves"]} and cell[:3] != self.pos:
                    self.change(cell, name)
            self.day -= 0.7 / DAY_STEPS
            self.pitch = min(60.0, self.pitch + 1)
            self.frame()
        self.event("milestone", "bloom")
        self.wait(20)

    def great_tree(self, x: int, y: int, z: int) -> list[tuple[Cell, str]]:
        """Every block of the grown tree, root first, so that placing them in order looks like growth."""
        wood: dict[Cell, float] = {}
        limbs: list[tuple[float, float, float, float, float, int]] = [(x, y, z, 0.0, 0.0, 0)]
        tips: list[tuple[float, float, float, float]] = []
        while limbs:
            a, b, c, lean, turn, depth = limbs.pop()
            length = (11, 6, 5)[depth]
            for i in range(length * 2):
                bend = lean + i * 0.015
                a += math.sin(bend) * math.cos(turn) * 0.5
                c += math.sin(bend) * math.sin(turn) * 0.5
                b += math.cos(bend) * 0.5
                thick = (1.0 if i < 15 else 0.6) if depth == 0 else 0.0
                for dx in (-1, 0, 1) if thick else (0,):
                    for dz in (-1, 0, 1) if thick else (0,):
                        if abs(dx) + abs(dz) <= thick + (i < 3):
                            wood.setdefault((round(a) + dx, round(b), round(c) + dz), b + depth * 2)
            if depth < 2:
                count = 5 if depth == 0 else 2
                for n in range(count):
                    aim = turn + n * math.tau / count + self.rng.random() * 0.5
                    limbs.append((a, b, c, 0.75 + self.rng.random() * 0.35, aim, depth + 1))
            if depth:
                tips.append((a, b, c, 3.3 if depth == 2 else 2.8))
        petals: dict[Cell, float] = {}
        for a, b, c, wide in tips:
            for dx in range(-4, 5):
                for dy in range(-2, 4):
                    for dz in range(-4, 5):
                        far = math.sqrt(dx * dx + dy * dy * 2.2 + dz * dz) + self.rng.random() * 0.7
                        cell = (round(a) + dx, round(b) + dy, round(c) + dz)
                        if far < wide and cell not in wood and cell[1] < Y:
                            petals.setdefault(cell, b + far * 1.5 + 6)
        cells = [(when, cell, "heartwood") for cell, when in wood.items()]
        cells += [(when, cell, "blossom") for cell, when in petals.items()]
        return [(cell, name) for _, cell, name in sorted(cells)]


def make_film(seed: int = 7) -> dict[str, Any]:
    scene = Scene(seed)
    scene.generate()
    start = bytearray(scene.world)
    scene = Scene(seed)
    scene.play()
    for x, y, z in scene.frames[0].pop("_vein"):
        start[(y * Z + z) * X + x] = ID["iron_ore"]
    return {
        "schema": "deeproot-film/1",
        "synthetic": True,
        "seed": seed,
        "size": [X, Y, Z],
        "palette": PALETTE,
        "blocks": [[block, len(list(run))] for block, run in groupby(start)],
        "frames": scene.frames,
        "result": {"status": "won", "steps": scene.step, "milestones": scene.milestones},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    film = make_film(args.seed)
    args.output.write_text(json.dumps(film, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {args.output}: SYNTHETIC, {len(film['frames'])} frames, {film['result']['milestones']}")


if __name__ == "__main__":
    main()
