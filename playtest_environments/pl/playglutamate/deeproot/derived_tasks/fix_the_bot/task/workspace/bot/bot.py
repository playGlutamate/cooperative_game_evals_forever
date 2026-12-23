"""The reference bot. It sees only what `observe` gives and returns one action at a time.

Three layers: a memory of what it has felt, a path search that walks, digs, bridges and climbs, and a plan
that always works on the first unfinished need. The numbers in `DEFAULTS` are what training changes.
"""

from __future__ import annotations

import heapq
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

type Observation = dict[str, Any]
type Act = dict[str, Any]
type Cell = int  # x + 64 * z + 4096 * y

X, Z, Y = 1, 64, 4096
SIZE, TALL = 64, 48
SIDES = (X, -X, Z, -Z)
SIX = (X, -X, Z, -Z, Y, -Y)
DIRECTION = {X: "east", -X: "west", Z: "south", -Z: "north"}
NEVER = 10**6

DEFAULTS: dict[str, float] = {
    "logs": 9,  # logs to gather before the first workbench
    "stone": 34,  # stone to gather before leaving the first quarry
    "eat_at": 13,  # eat when food falls to this
    "hunt_at": 9,  # look for food when it falls to this and none is carried
    "larder": 3,  # meals to carry before the Rootworld
    "hide_at": 7,  # wall yourself in when health falls to this and something is near
    "leave_at": 16,  # health at which to come out again
    "fight_range": 5,  # stop working when an enemy is this close
    "mine_depth": 20,  # the level at which to search for iron
    "torch_every": 14,  # steps underground between torches
    "boss_health": 17,  # health wanted before the lair
    "unknown_cost": 4,  # how much the path search fears what it has not felt
    "greed": 2.0,  # above 1 the path search is faster and its paths a little longer
    "dig_weight": 1.0,  # how much it fears digging, against walking
}

# How the bot judges a place to stand in the fight, in each phase of the worm. At 0 it knows nothing.
PHASES = ("circle", "charge", "stunned")
FEATURES = ("head", "body", "contact", "marked", "aside", "still", "ember", "room")
DEFAULTS.update({f"{phase}.{name}": 0.0 for phase in PHASES for name in FEATURES})

HARDNESS = {
    "s": (8, "pick", 1), "d": (2, "", 0), "g": (2, "", 0), "a": (2, "", 0), "L": (6, "axe", 0),
    "l": (1, "", 0), "P": (6, "axe", 0), "p": (1, "", 0), "k": (4, "axe", 0), "W": (4, "axe", 0),
    "F": (8, "pick", 1), "c": (9, "pick", 1), "i": (12, "pick", 2), "D": (20, "pick", 3),
    "G": (30, "pick", 3),
    "r": (10, "pick", 1), "m": (3, "", 0), "b": (1, "", 0), "u": (1, "", 0), "B": (1, "", 0),
    "n": (2, "", 0), "x": (2, "", 0),
}  # fmt: skip
OPEN = b".~toe'fv"
FREE = b".'fv"  # open, dry, and nothing worth keeping in it
UNKNOWN = ord("?")
AIR, WATER, EMBER = ord("."), ord("~"), ord("e")
TOOLS = {
    "pick": (("iron_pick", 3, 5), ("stone_pick", 2, 3), ("wood_pick", 1, 2)),
    "axe": (("stone_axe", 2, 3), ("wood_axe", 1, 2)),
}
HOSTILE = {"husk", "rootling", "gnaw", "gnaw_segment"}
WORM = {"gnaw", "gnaw_segment"}
MEALS = {"cooked_meat": 8, "meat": 3, "glowcap": 3, "berry": 2}
SURFACE = 24


def cell(x: int, y: int, z: int) -> Cell:
    return x + Z * z + Y * y


def place(c: Cell) -> list[int]:
    return [c & 63, c >> 12, c >> 6 & 63]


def far(a: Cell, b: Cell) -> int:
    return abs((a & 63) - (b & 63)) + abs((a >> 6 & 63) - (b >> 6 & 63)) + abs((a >> 12) - (b >> 12))


def climb(a: Cell, b: Cell) -> int:
    """Like `far`, but it knows that going up means digging or building."""
    rise = (b >> 12) - (a >> 12)
    return far(a, b) + (2 * rise if rise > 0 else 0)


def trained() -> dict[str, float]:
    """The numbers that training found, if they lie beside this file."""
    file = Path(__file__).with_name("params.json")
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}


class Bot:
    def __init__(self, params: dict[str, float] | None = None) -> None:
        self.p = {**DEFAULTS, **(trained() if params is None else params)}
        self.map = bytearray(b"?" * (SIZE * SIZE * TALL))
        self.path: list[Cell] = []
        self.goal_name = ""
        self.seen: dict[tuple[int, int, int], int] = {}  # coarse places already visited
        self.waypoint: tuple[int, int, int] | None = None
        self.hiding = False
        self.last_strike = -10
        self.last_torch = -100
        self.avoid: dict[Cell, int] = {}  # targets that could not be reached, and until when
        self.stuck = 0
        self.before: tuple[Any, ...] = ()
        self.doing = ""
        self.quarried = False
        self.planted = False
        self.stocked = False
        self.tried: dict[tuple[int, int, int], int] = {}  # places explored or given up
        self.failed: dict[str, int] = {}  # searches that found nothing, and when to try again
        self.charge = ""  # what the worm did a step ago
        self.marked = (0, 0)

    # --- Senses -----------------------------------------------------------------------------------------

    def look(self, o: Observation) -> None:
        self.o = o
        self.inv: dict[str, int] = o["inventory"]
        self.me = cell(*o["pos"])
        self.y = o["pos"][1]
        self.step = o["step"]
        view = o["blocks"]
        (_, y0, z0), (wide, high, deep) = view["origin"], view["size"]
        x0 = self.o["pos"][0] - wide // 2
        cells, at = view["cells"].encode(), 0
        for y in range(y0, y0 + high):
            for z in range(z0, z0 + deep):
                i = cell(x0, y, z)
                self.map[i : i + wide] = cells[at : at + wide]
                at += wide
        self.costs = [0] * 256
        for code in range(256):
            self.costs[code] = NEVER
        for code in OPEN:
            self.costs[code] = 0
        for letter, (hard, kind, tier) in HARDNESS.items():
            speed, have = 1, 0
            for name, level, fast in TOOLS.get(kind, ()):
                if name in self.inv:
                    speed, have = fast, level
                    break
            if have >= tier:
                self.costs[ord(letter)] = -(-hard // speed)
        self.costs[UNKNOWN] = int(self.p["unknown_cost"])
        self.enemies = [m for m in o["mobs"] if m["kind"] in HOSTILE]
        spot = (o["pos"][0] // 6, self.y // 8, o["pos"][2] // 6)
        self.seen[spot] = self.seen.get(spot, 0) + 1

    def count(self, item: str) -> int:
        return self.inv.get(item, 0)

    def is_open(self, c: Cell) -> bool:
        return self.map[c] in OPEN

    def find(self, letters: str, low: int = 1, high: int = TALL - 1) -> list[Cell]:
        found = []
        start, stop = low * Y, (high + 1) * Y
        for letter in letters:
            i = self.map.find(letter.encode(), start, stop)
            while i >= 0:
                if self.avoid.get(i, 0) <= self.step:
                    found.append(i)
                i = self.map.find(letter.encode(), i + 1, stop)
        found.sort(key=lambda c: far(c, self.me))
        return found

    # --- Paths ------------------------------------------------------------------------------------------

    def search(
        self, goals: Callable[[Cell], bool], guess: Callable[[Cell], int], limit: int = 6000
    ) -> list[Cell]:
        """A* over places to stand. Every edge is one that `follow` knows how to carry out.

        Out of patience, it settles for the place that looked nearest to the goal, if that is any progress.
        """
        world, cost, weight, greed = self.map, self.costs, self.p["dig_weight"], self.p["greed"]
        start = self.me
        best = {start: 0.0}
        came: dict[Cell, Cell] = {}
        queue = [(float(guess(start)), start)]
        done: set[Cell] = set()
        spare = sum(self.count(n) for n in ("dirt", "stone", "sand"))
        nearest, least = start, guess(start) - 4

        def trace(c: Cell) -> list[Cell]:
            path = [c]
            while c != start:
                c = came[c]
                path.append(c)
            return path[-2::-1]

        while queue and limit:
            _, c = heapq.heappop(queue)
            if c in done:
                continue
            if goals(c):
                return trace(c)
            done.add(c)
            left = guess(c)
            if left < least:
                nearest, least = c, left
            limit -= 1
            here = best[c]
            above = cost[world[c + 2 * Y]] if c < (TALL - 3) * Y else NEVER
            x, z = c & 63, c >> 6 & 63
            edges: list[tuple[Cell, float]] = []
            for side in SIDES:
                if (x == 1 and side == -X) or (x == 62 and side == X):
                    continue
                if (z == 1 and side == -Z) or (z == 62 and side == Z):
                    continue
                n = c + side
                head = cost[world[n + Y]]
                if head >= NEVER:
                    continue
                feet, below = world[n], world[n - Y]
                if cost[feet] < NEVER:
                    price = 1 + weight * (cost[feet] + head)
                    if feet == WATER:  # swimmers rise to the surface
                        up = n
                        while world[up + Y] == WATER:
                            up += Y
                        if world[up + Y] in OPEN:
                            edges.append((up, price + 1 + (up - n) / Y))
                    elif below not in OPEN:
                        if feet != EMBER:
                            edges.append((n, price))
                        if cost[below] < NEVER and c > 3 * Y:
                            down = n - Y
                            if world[down - Y] not in OPEN:
                                edges.append((down, price + weight * cost[below]))
                    else:
                        down, drop = n - Y, 1
                        while drop < 8 and down > 3 * Y and world[down] != WATER and world[down - Y] in OPEN:
                            down, drop = down - Y, drop + 1
                        if world[down] != EMBER and (world[down] == WATER or world[down - Y] not in OPEN):
                            edges.append((down, price + drop - 1 + 12 * max(0, drop - 3)))
                        if spare > 3:
                            edges.append((n, price + 2.5))
                if feet not in OPEN and above < NEVER:
                    up = cost[world[n + 2 * Y]] if n < (TALL - 3) * Y else NEVER
                    if up < NEVER:
                        edges.append((n + Y, 1 + weight * (above + head + up)))
            if above < NEVER and spare > 3 and world[c] != WATER:
                edges.append((c + Y, 2.5 + weight * above))
            floor = world[c - Y]
            if c > 3 * Y and floor not in OPEN and cost[floor] < NEVER and world[c] != WATER:
                down, drop = c - Y, 1
                while drop < 8 and down > 3 * Y and world[down] != WATER and world[down - Y] in OPEN:
                    down, drop = down - Y, drop + 1
                if world[down] != EMBER and world[down - Y] not in OPEN:
                    edges.append((down, drop + weight * cost[floor] + 12 * max(0, drop - 3)))
            for n, price in edges:
                total = here + price
                if total < best.get(n, 1e9):
                    best[n] = total
                    came[n] = c
                    heapq.heappush(queue, (total + greed * guess(n), n))
        return trace(nearest) if nearest != start else []

    def follow(self) -> Act | None:
        """The next action on the way to the first place in `self.path`."""
        while self.path and self.path[0] == self.me:
            self.path.pop(0)
        if not self.path:
            return None
        me, to = self.me, self.path[0]
        if self.is_open(me - Y) and self.map[me] != WATER and self.map[me - Y] != WATER:
            return {"name": "wait"}  # still falling
        if self.map[me] == WATER and self.map[me + Y] == WATER and self.is_open(me + 2 * Y):
            return {"name": "wait"}  # still rising
        rise = (to >> 12) - (me >> 12)
        flat = (to & 4095) - (me & 4095)
        if flat == 0:
            if rise == 1:
                return self.clear(me + 2 * Y) or self.fill(me)
            if rise < 0:
                return self.clear(me - Y) or {"name": "wait"}
            return None
        if flat not in DIRECTION:
            return None
        n = me + flat
        if rise > 0 and self.map[n] == WATER:  # step in, and the water does the rest
            return self.clear(n + Y) or {"name": "move", "args": {"dir": DIRECTION[flat]}}
        if rise > 1:
            return None
        if rise == 1:
            if self.is_open(n):
                return None
            todo = [me + 2 * Y, n + Y, n + 2 * Y]
        elif rise == 0:
            todo = [n + Y, n]
        else:
            todo = [n + Y, n, n - Y]
        for c in todo:
            act = self.clear(c)
            if act:
                return act
        if rise == 0 and self.is_open(n - Y) and WATER not in (self.map[n], self.map[n - Y]):
            return self.fill(n - Y)
        return {"name": "move", "args": {"dir": DIRECTION[flat]}}

    def clear(self, c: Cell) -> Act | None:
        if self.is_open(c):
            return None
        return {"name": "mine", "args": {"at": place(c)}}

    def fill(self, c: Cell) -> Act | None:
        if self.map[c] in b"to":
            return {"name": "mine", "args": {"at": place(c)}}
        for name in ("dirt", "stone", "sand"):
            if self.count(name):
                return {"name": "place", "args": {"block": name, "at": place(c)}}
        return None

    def go(self, name: str, goals: Callable[[Cell], bool], guess: Callable[[Cell], int]) -> Act | None:
        """Keeps to a path until it ends, breaks or stops making progress."""
        if name != self.goal_name or not self.path or self.stuck > 12:
            self.stuck = 0
            self.goal_name = name
            self.path = self.search(goals, guess)
        act = self.follow()
        if act is None and not goals(self.me):
            if self.failed.get(name, 0) > self.step:
                return None
            self.path = self.search(goals, guess)
            act = self.follow()
            if act is None:
                self.failed[name] = self.step + 25
        return act

    def reach(self, name: str, targets: Iterable[Cell]) -> Act | None:
        """Go and stand right beside the nearest of some blocks."""
        chosen = list(targets)[:10]
        if not chosen:
            return None
        beside = {t + s for t in chosen for s in SIDES} | {t + s - Y for t in chosen for s in SIDES}
        beside |= {t - 2 * Y for t in chosen} | {t + Y for t in chosen}
        act = self.go(name, beside.__contains__, lambda c: max(0, min(climb(c, t) for t in chosen) - 2))
        if act is None:
            for t in chosen:
                self.avoid[t] = self.step + 300
        return act

    def explore(self, level: int | None) -> Act | None:
        """Go to the nearest part of the world not yet visited. `level` None stays on the ground."""
        band = (level if level is not None else 28) // 8
        if self.waypoint is None or self.near_waypoint() or self.stuck > 12:
            if self.waypoint:
                self.tried[self.waypoint] = self.tried.get(self.waypoint, 0) + 1
            x, z = self.me & 63, self.me >> 6 & 63
            options = []
            for wx in range(5, 62, 9):
                for wz in range(5, 62, 9):
                    visits = sum(
                        self.seen.get((wx // 6 + a, band + b, wz // 6 + c), 0) > 0
                        for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)
                    )  # fmt: skip
                    again = self.tried.get((wx, level if level is not None else -1, wz), 0)
                    options.append((visits * 4 + again * 80 + abs(wx - x) + abs(wz - z), wx, wz))
            _, wx, wz = min(options)
            self.waypoint = (wx, level if level is not None else -1, wz)
            self.path = []
        wx, wy, wz = self.waypoint

        def there(c: Cell) -> bool:
            flat = abs((c & 63) - wx) + abs((c >> 6 & 63) - wz)
            return flat <= 3 and (c >> 12 >= SURFACE if wy < 0 else abs((c >> 12) - wy) <= 2)

        def guess(c: Cell) -> int:
            flat = abs((c & 63) - wx) + abs((c >> 6 & 63) - wz)
            up = (SURFACE if wy < 0 else wy - 2) - (c >> 12)
            down = 0 if wy < 0 else (c >> 12) - wy - 2
            return max(0, flat - 3) + max(0, 3 * up, down)

        act = self.go(f"explore {self.waypoint}", there, guess)
        if act is None:
            self.tried[self.waypoint] = self.tried.get(self.waypoint, 0) + 1
            self.waypoint = None
        return act

    def near_waypoint(self) -> bool:
        if self.waypoint is None:
            return False
        wx, wy, wz = self.waypoint
        flat = abs((self.me & 63) - wx) + abs((self.me >> 6 & 63) - wz)
        return flat <= 3 and (self.y >= SURFACE if wy < 0 else abs(self.y - wy) <= 2)

    # --- Skills -----------------------------------------------------------------------------------------

    def gather(self, letters: str, low: int = 1, high: int = TALL - 1) -> Act | None:
        found = self.find(letters, low, high)
        eye = self.me + Y
        for t in found[:12]:
            a, b, c = (t & 63) - (eye & 63), (t >> 12) - (eye >> 12), (t >> 6 & 63) - (eye >> 6 & 63)
            if a * a + b * b + c * c <= 20 and any(self.is_open(t + s) for s in SIX):
                if self.costs[self.map[t]] < NEVER:
                    return {"name": "mine", "args": {"at": place(t)}}
        return self.reach(f"gather {letters}", found)

    def craft(self, item: str) -> Act:
        return {"name": "craft", "args": {"item": item}}

    def station(self, name: str, letter: str) -> Act | None:
        """None once the station stands within reach of crafting."""
        for t in self.find(letter)[:3]:
            x, y, z = place(t)
            if abs(x - (self.me & 63)) <= 4 and abs(z - (self.me >> 6 & 63)) <= 4 and -2 <= y - self.y <= 3:
                return None
        if self.count(name):
            for c in [self.me + s + up for up in (0, Y) for s in SIDES]:
                if self.map[c] in FREE and any(not self.is_open(c + s) for s in SIX):
                    return {"name": "place", "args": {"block": name, "at": place(c)}}
            for s in SIDES:
                act = self.clear(self.me + s)
                if act and self.costs[self.map[self.me + s]] < NEVER:
                    return act
        return self.reach(name, self.find(letter)) or self.craft(name)

    def furnace(self) -> Act | None:
        if not self.count("furnace") and not self.find("F"):
            return self.planks(6) or self.station("workbench", "W") or self.craft("furnace")
        return self.station("furnace", "F")

    def pack(self) -> Act | None:
        """Takes the workbench and the furnace along."""
        for letter in "WF":
            for t in self.find(letter)[:1]:
                if far(t, self.me) <= 9 and self.costs[ord(letter)] < NEVER:
                    return self.gather(letter)
        return None

    def planks(self, wanted: int) -> Act | None:
        if self.count("plank") >= wanted:
            return None
        if self.count("log"):
            return self.craft("plank")
        return self.gather("LP") or self.explore(None)

    # --- Staying alive ----------------------------------------------------------------------------------

    def survive(self) -> Act | None:
        food, health = self.o["food"], self.o["health"]
        if self.map[self.me] == EMBER:
            self.path = []
            return self.out_of_ember()
        meals = [n for n in MEALS if self.count(n)]
        for name in meals:
            if food <= self.p["eat_at"] or (health < 12 and food < 14):
                if food + MEALS[name] <= 21 or food <= self.p["eat_at"]:
                    return {"name": "eat", "args": {"item": name}}
        near = []
        for m in self.enemies:
            if m["kind"] in WORM:
                continue
            x, y, z = m["pos"]
            flat = max(abs(x - (self.me & 63)), abs(z - (self.me >> 6 & 63)))
            if abs(y - self.y) <= 4:
                near.append((flat, m))
        near.sort(key=lambda n: -n[0])
        worm = any(m["kind"] in WORM for m in self.enemies)
        if self.hiding and (health >= self.p["leave_at"] or worm):
            self.hiding = False
        if health <= self.p["hide_at"] and near and near[0][0] <= 9 and len(near) == len(self.enemies):
            self.hiding = True
        if self.hiding:
            wall = self.bunker()
            if wall:
                return wall
            if health < self.p["leave_at"] and food >= 12:
                return {"name": "wait"}
            self.hiding = False
        if near and near[0][0] <= self.p["fight_range"]:
            flat, m = near[0]
            x, y, z = m["pos"]
            dy = min(abs(y + up - self.y - 1) for up in range(2 if m["kind"] == "husk" else 1))
            reach = (x - (self.me & 63)) ** 2 + (z - (self.me >> 6 & 63)) ** 2 + dy * dy
            if reach <= 7:
                if self.step - self.last_strike >= 3:
                    self.last_strike = self.step
                    return {"name": "attack", "args": {"id": m["id"]}}
                if self.count("stone_sword") + self.count("iron_sword") == 0:
                    return self.back_off(x, z)
        return None

    def out_of_ember(self) -> Act:
        """Straight to the nearest edge."""
        for steps in range(1, 8):
            for side in SIDES:
                edge = self.me + side * steps
                up = edge if self.is_open(edge) else edge + Y
                if self.map[edge] != EMBER and self.is_open(up) and self.is_open(up + Y):
                    return {"name": "move", "args": {"dir": DIRECTION[side]}}
        return self.shake()

    def back_off(self, x: int, z: int) -> Act | None:
        options = []
        for side, name in DIRECTION.items():
            n = self.me + side
            if self.is_open(n) and self.is_open(n + Y) and not self.is_open(n - Y):
                options.append((-(abs((n & 63) - x) + abs((n >> 6 & 63) - z)), name))
        return {"name": "move", "args": {"dir": min(options)[1]}} if options else None

    def bunker(self) -> Act | None:
        """Closes every open side with a block. None when it is done or there is nothing to do it with."""
        taken = {cell(*m["pos"]) for m in self.enemies}
        for c in [self.me + s + up for up in (0, Y) for s in SIDES] + [self.me + 2 * Y]:
            if self.is_open(c) and c not in taken and any(not self.is_open(c + s) for s in SIX):
                return self.fill(c)
        return None

    def feed(self) -> Act | None:
        """Hunt or pick, nearest first. Glowcaps are the food of the Rootworld."""
        if self.y < 14:
            act = self.gather("o", 1, 13)
            if act:
                return act
        if self.goal_name == "gather b" and self.path:  # finish what was begun
            act = self.gather("b")
            if act:
                return act
        herd = [m for m in self.o["mobs"] if m["kind"] == "puffling" and abs(m["pos"][1] - self.y) <= 6]
        if herd and self.failed.get("hunt", 0) <= self.step:
            m = min(herd, key=lambda m: far(cell(*m["pos"]), self.me))
            at = cell(*m["pos"])
            x, y, z = m["pos"]
            if (x - (self.me & 63)) ** 2 + (z - (self.me >> 6 & 63)) ** 2 + (y - self.y - 1) ** 2 <= 7:
                if self.step - self.last_strike >= 3:
                    self.last_strike = self.step
                    return {"name": "attack", "args": {"id": m["id"]}}
                return {"name": "wait"}
            if self.goal_name != "hunt" or len(self.path) <= 2:
                self.path = []
            act = self.go("hunt", lambda c: far(c, at) <= 2, lambda c: max(0, far(c, at) - 2))
            if act and (not self.path or far(self.path[-1], at) <= 2):
                return act
            self.failed["hunt"] = self.step + 100  # out of reach: look for something else for a while
        return self.gather("b") or self.explore(None)

    # --- The plan ---------------------------------------------------------------------------------------

    def act(self, observation: Observation) -> Act:
        self.look(observation)
        now = (self.me, self.map.count(b"."), len(self.inv), sum(self.inv.values()))
        self.stuck = self.stuck + 1 if now == self.before else 0
        self.before = now
        act = self.survive()
        if act is None:
            act = self.plan()
        if self.stuck >= 30 and self.doing != "bloom" and not self.hiding:
            return self.shake()
        return act or {"name": "wait"}

    def shake(self) -> Act:
        """Nothing has changed for a long time: drop the plan and force a way out, a new side each time."""
        self.path, self.waypoint = [], None
        side = SIDES[self.step // 12 % 4]
        for c in (self.me + side + Y, self.me + side, self.me + 2 * Y):
            if self.map[c] not in OPEN and self.costs[self.map[c]] < NEVER:
                return {"name": "mine", "args": {"at": place(c)}}
        return {"name": "move", "args": {"dir": DIRECTION[side]}}

    def plan(self) -> Act | None:
        have = self.count
        if self.o["food"] <= self.p["hunt_at"] and not any(have(n) for n in MEALS):
            return self.say("feed", self.feed())
        if not have("wood_pick") and not have("stone_pick"):
            return self.say("wood", self.first_tools())
        if not (have("stone_pick") and have("stone_sword")):
            return self.say("stone", self.stone_tools())
        worn = self.o["worn"]
        if len(worn) < 3 or not have("iron_pick") or not have("iron_sword"):
            return self.say("iron", self.iron())
        if self.planted:
            return self.say("bloom", self.watch())
        if have("heartseed"):
            return self.say("home", self.home())
        if any(m["kind"] == "gnaw" for m in self.o["mobs"]):
            return self.say("boss", self.fight())
        return self.say("descend", self.descend())

    def descend(self) -> Act | None:
        """Follows the living root from the sapling down to the lair."""
        if self.y >= 16 and self.count("meat") and self.find("F") and self.count("plank"):
            return self.station("furnace", "F") or self.craft("cooked_meat")
        act = self.pack()
        if act:
            return act
        if self.y < 14 or self.map.find(b"H") >= 0:
            meals = [n for n in MEALS if self.count(n)]
            if self.o["health"] < self.p["boss_health"] and self.o["food"] >= 12 and not self.enemies:
                return {"name": "wait"}
            if meals and self.o["food"] < 12:
                return {"name": "eat", "args": {"item": meals[0]}}
        if "rootworld" in self.o["milestones"] or self.y < 14:
            act = self.gather("G", 1, 13) or self.explore(5)
            if act:
                return act
        tip = cell(*self.o["sapling"]) - Y
        if self.map[tip] != ord("R"):
            tip = cell(*self.o["sapling"])
        queue, seen = [tip], {tip}
        for c in queue:
            tip = c
            for side in SIX:
                n = c + side
                if n not in seen and self.map[n] in b"RH":
                    seen.add(n)
                    queue.append(n)
        return self.go(f"root {tip}", lambda c: far(c, tip) <= 3, lambda c: max(0, far(c, tip) - 3))

    def fight(self) -> Act | None:
        """Strike what is in reach, the head first. Otherwise take the step the learned weights prefer."""
        if self.y >= 14:
            return self.explore(5)
        x, _, z = self.o["pos"]
        worm = [m for m in self.o["mobs"] if m["kind"] in WORM]
        head = next(m for m in worm if m["kind"] == "gnaw")
        phase = head["act"] if head["act"] in PHASES else "circle"
        if phase == "charge" and self.charge != "charge":
            self.marked = (x, z)  # the worm charges at where we stand now
        self.charge = phase
        if self.step - self.last_strike >= 3:
            for m in [head, *worm]:
                a, b, c = (p - q for p, q in zip(m["pos"], self.o["pos"], strict=True))
                if a * a + c * c + (b - 1) ** 2 <= 7:
                    self.last_strike = self.step
                    return {"name": "attack", "args": {"id": m["id"]}}
        weights = [self.p[f"{phase}.{name}"] for name in FEATURES]
        best, choice = self.value(self.me, weights, head, worm, still=1), None
        for side in SIDES:
            to = self.landing(self.me + side)
            if to is None:
                continue
            value = self.value(to, weights, head, worm, still=0)
            if value > best:
                best, choice = value, side
        return {"name": "wait"} if choice is None else {"name": "move", "args": {"dir": DIRECTION[choice]}}

    def landing(self, n: Cell) -> Cell | None:
        """Where a step onto the next column ends, or None if it cannot be taken or ends in ember."""
        if not self.is_open(n):
            n += Y
            if not self.is_open(self.me + 2 * Y):
                return None
        if not (self.is_open(n) and self.is_open(n + Y)):
            return None
        for _ in range(3):
            if not self.is_open(n - Y):
                break
            n -= Y
        return None if self.map[n] == EMBER or self.is_open(n - Y) else n

    def value(self, c: Cell, weights: list[float], head: Any, worm: list[Any], still: int) -> float:
        x, _, z = place(c)
        hx, _, hz = head["pos"]
        near = min(abs(m["pos"][0] - x) + abs(m["pos"][2] - z) for m in worm)
        beside = [c + s for s in SIDES]
        features = (
            (abs(hx - x) + abs(hz - z)) / 10,
            float(near <= 1),
            min(near, 6) / 6,
            (abs(self.marked[0] - x) + abs(self.marked[1] - z)) / 5,
            min(abs(hx - x), abs(hz - z)) / 5,
            float(still),
            sum(self.map[b] == EMBER or self.map[b - Y] == EMBER for b in beside) / 4,
            sum(self.is_open(b) and self.is_open(b + Y) for b in beside) / 4,
        )
        return sum(w * f for w, f in zip(weights, features, strict=True))

    def home(self) -> Act | None:
        x, y, z = (a - b for a, b in zip(self.o["sapling"], self.o["pos"], strict=True))
        at = cell(*self.o["sapling"])
        if x * x + z * z + (y - 1) ** 2 <= 2:
            self.planted = True
            return {"name": "plant"}
        return self.go("home", lambda c: far(c, at) <= 3, lambda c: max(0, climb(c, at) - 3))

    def watch(self) -> Act | None:
        """Steps back from the growing tree, then turns to look at it."""
        x, _, z = (a - b for a, b in zip(self.o["sapling"], self.o["pos"], strict=True))
        toward = (X if x > 0 else -X) if abs(x) > abs(z) else (Z if z > 0 else -Z)
        if max(abs(x), abs(z)) < 9 and self.stuck < 2:
            n = self.me - toward
            if any(self.is_open(n + up) and self.is_open(n + up + Y) for up in (0, Y)):
                return {"name": "move", "args": {"dir": DIRECTION[-toward]}}
        return {"name": "wait"}

    def say(self, doing: str, act: Act | None) -> Act | None:
        self.doing = doing
        return act

    def first_tools(self) -> Act | None:
        have = self.count
        bench = have("workbench") or self.find("W")
        wood = have("log") + have("plank") / 4
        if not bench:
            if wood < self.p["logs"]:
                return self.gather("LP") or self.explore(None)
            return self.planks(6) or self.craft("workbench")
        return self.planks(4) or self.station("workbench", "W") or self.craft("wood_pick")

    def stone_tools(self) -> Act | None:
        have = self.count
        if not have("wood_axe") and not have("stone_axe") and have("plank") + 4 * have("log") >= 6:
            return self.planks(3) or self.station("workbench", "W") or self.craft("wood_axe")
        if have("stone") < (4 if have("stone_pick") else 10):
            return self.pack() or self.gather("s", 17) or self.explore(None)
        act = self.planks(3) or self.station("workbench", "W")
        if act:
            return act
        return self.craft("stone_pick" if not have("stone_pick") else "stone_sword")

    def iron(self) -> Act | None:
        """Everything that iron makes, with ore and coal gathered along the way."""
        have, worn = self.count, self.o["worn"]
        order = [("iron_sword", 4), ("iron_plate", 7), ("iron_helm", 5), ("iron_boot", 4), ("iron_pick", 4)]
        left = [(n, k) for n, k in order if n not in worn and not have(n)]
        need = sum(k for _, k in left)
        ore = have("iron_ore") + have("ingot")
        if self.y < 24 and have("torch") and self.step - self.last_torch >= self.p["torch_every"]:
            for s in SIDES:
                c = self.me + s
                if self.map[c] == AIR and not self.is_open(c - Y):
                    self.last_torch = self.step
                    return {"name": "place", "args": {"block": "torch", "at": place(c)}}
        if (ore >= need > 0 and have("coal") + have("ingot") >= need and have("stone") >= 10) or (
            have("ingot") and self.find("F") and ore >= need
        ):
            if have("meat") and self.find("F") and have("plank"):
                return self.station("furnace", "F") or self.craft("cooked_meat")
            if have("ingot") < need and have("iron_ore"):
                return self.furnace() or self.craft("ingot")
            return self.planks(3) or self.station("workbench", "W") or self.craft(left[0][0])
        act = self.pack()
        if act:
            return act
        meals = have("berry") / 4 + have("meat") / 2 + have("cooked_meat")
        herd = any(m["kind"] == "puffling" for m in self.o["mobs"])
        self.stocked = self.stocked or meals >= self.p["larder"] or self.y < 24 or self.step > 700
        if not self.stocked and (herd or self.find("b", 24)):
            return self.feed()
        if have("plank") < 12 and self.y > 24 and 0.25 <= self.o["day"] < 0.72:
            return self.planks(12)
        if have("coal") > 5 and have("torch") < 4 and have("plank") > 3:
            return self.craft("torch")
        self.quarried = self.quarried or have("stone") >= self.p["stone"]
        if not self.quarried or have("stone") < 12:
            act = self.gather("s", 17)
            if act:
                return act
        level = int(self.p["mine_depth"])
        night = not 0.25 <= self.o["day"] < 0.72
        top = 22 if night else TALL - 1
        if ore < need:
            act = self.gather("i", 1, top)
            if act:
                return act
        if have("coal") + have("ingot") < need + 3:
            act = self.gather("c", 1, top)
            if act:
                return act
        return self.explore(level)
