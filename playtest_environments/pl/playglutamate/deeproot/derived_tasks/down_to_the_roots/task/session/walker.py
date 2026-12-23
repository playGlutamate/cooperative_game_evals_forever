"""How the tools find their way: a memory of what the player has felt, and a path search over it.

Taken from the reference bot, without its plan, its fight and its numbers. A frozen copy, so that a better bot
does not change this task.
"""

from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable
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


class Walker:
    """Remembers the world and turns "go there" into single actions. It never decides where to go."""

    def __init__(self) -> None:
        self.map = bytearray(b"?" * (SIZE * SIZE * TALL))
        self.path: list[Cell] = []
        self.goal_name = ""
        self.avoid: dict[Cell, int] = {}  # targets that could not be reached, and until when
        self.failed: dict[str, int] = {}  # searches that found nothing, and when to try again
        self.stuck = 0
        self.before: tuple[Any, ...] = ()

    def look(self, o: Observation) -> None:
        self.o = o
        self.inv: dict[str, int] = o["inventory"]
        self.me = cell(*o["pos"])
        self.y = o["pos"][1]
        self.step = o["step"]
        view = o["blocks"]
        (x0, y0, z0), (wide, high, deep) = view["origin"], view["size"]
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
        self.costs[UNKNOWN] = 4
        carried = sum(self.inv.values())
        now = (self.me, self.map.count(b"."), carried)
        self.stuck = self.stuck + 1 if now == self.before else 0
        self.before = now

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

    def search(
        self, goals: Callable[[Cell], bool], guess: Callable[[Cell], int], limit: int = 6000
    ) -> list[Cell]:
        """A* over places to stand. Every edge is one that `follow` knows how to carry out.

        Out of patience, it settles for the place that looked nearest to the goal, if that is any progress.
        """
        world, cost, weight, greed = self.map, self.costs, 1.0, 2.0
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
