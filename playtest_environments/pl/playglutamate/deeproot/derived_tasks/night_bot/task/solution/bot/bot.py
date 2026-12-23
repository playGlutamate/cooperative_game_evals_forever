"""Lives through the first night: a workbench and a pick, then a closed hole deep in the rock."""

from collections import deque

WAYS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
SIX = ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))
OPEN = ".~t'fvoe"  # letters of the blocks that you can walk through
WOOD = "LP"
DEEP = 5  # a husk reaches two blocks down through earth, so the hole is deeper


class Bot:
    def __init__(self):
        self.been = []
        self.aim = None  # where it is exploring
        self.top = None  # where the hole was begun

    def act(self, seen):
        """Called once for each step. Returns the one thing to do now."""
        self.look(seen)
        have = seen["inventory"].get
        self.been.append((self.x, self.z))

        if self.top is None:
            if not have("wood_pick"):
                return self.make_pick(have)
            if not have("workbench"):
                return self.get("W")  # it comes along into the hole
            return self.find_ground(late=seen["step"] > 250)

        depth = self.top[1] - self.y
        if depth < DEEP or (have("stone", 0) < 4 and not have("stone_pick")):
            if self.can_dig():
                return mine(self.x, self.y - 1, self.z)
            if have("stone", 0) < 4 and not have("stone_pick"):
                return self.widen("s")
        if self.at(self.x, self.y + 2, self.z) in OPEN:
            return self.close(have)
        if not have("stone_pick"):
            if not any(abs(p[0] - self.x) + abs(p[2] - self.z) == 1 for p in self.find("W")):
                return self.set_bench()
            return craft("stone_pick")
        return wait()

    def make_pick(self, have):
        if not have("workbench") and not self.find("W"):
            if have("log", 0) < 3 and have("plank", 0) < 12:
                return self.get(WOOD)
            return craft("plank" if have("plank", 0) < 12 else "workbench")
        return self.put("workbench") if have("workbench") else craft("wood_pick")

    # --- The hole ---

    def solid(self, x, y, z):
        return self.at(x, y, z) not in OPEN + "?"

    def find_ground(self, late):
        """Walk to a place with nothing but earth and rock below, and no cave beside it."""

        def good(spot, wide):
            x, y, z = spot
            if y - 6 < self.origin[1] or y < 27:
                return False
            column = [self.at(x, y - d, z) for d in range(1, 7)]
            beside = [self.at(x + dx, y - d, z + dz) for d in range(1, 7) for dx, dz in WAYS.values()]
            if "R" in column + beside:  # the living root, which nothing can cut
                return False
            return column.count("s") >= 2 and all(
                self.solid(x + dx, y - d, z + dz)
                for d in range(1, 7)
                for dx in range(-wide, wide + 1)
                for dz in range(-wide, wide + 1)
            )

        for wide in (2, 1, 0) if late else (2, 1):
            if good((self.x, self.y, self.z), wide):
                self.top = (self.x, self.y, self.z)
                return mine(self.x, self.y - 1, self.z)
            way = self.path(lambda spot, wide=wide: good(spot, wide))
            if way:
                return move(way)
        return self.explore()

    def can_dig(self):
        """Not into a cave or water, and not through the living root."""
        return (
            self.at(self.x, self.y - 1, self.z) != "R"
            and self.solid(self.x, self.y - 1, self.z)
            and self.solid(self.x, self.y - 2, self.z)
        )

    def widen(self, letters):
        """Mine something beside the bot."""
        sides = [(self.x + dx, self.y + up, self.z + dz) for up in (0, 1) for dx, dz in WAYS.values()]
        for place in sorted(sides, key=lambda p: self.at(*p) not in letters):
            if self.solid(*place) and self.at(*place) != "R":
                return mine(*place)
        return wait()

    def close(self, have):
        """Put a lid over the head. What the bot carries most of is not needed any more."""
        for block in ("dirt", "stone", "sand", "log", "plank"):
            if have(block, 0) > (4 if block == "stone" and not have("stone_pick") else 0):
                return {"name": "place", "args": {"block": block, "at": [self.x, self.y + 2, self.z]}}
        return self.widen("dg")

    def set_bench(self):
        for dx, dz in WAYS.values():
            if self.at(self.x + dx, self.y, self.z + dz) in OPEN:
                at = [self.x + dx, self.y, self.z + dz]
                return {"name": "place", "args": {"block": "workbench", "at": at}}
        return self.widen("dg")

    # --- What the bot sees ---

    def look(self, seen):
        self.x, self.y, self.z = seen["pos"]
        self.origin, self.size = seen["blocks"]["origin"], seen["blocks"]["size"]
        self.cells = seen["blocks"]["cells"]

    def at(self, x, y, z):
        """The letter of a block, or "?" if it is too far away to see."""
        x, y, z = x - self.origin[0], y - self.origin[1], z - self.origin[2]
        wide, high, deep = self.size
        if 0 <= x < wide and 0 <= y < high and 0 <= z < deep:
            return self.cells[x + wide * (z + deep * y)]
        return "?"

    def find(self, letters):
        """The places of all such blocks with an open side, the nearest first. Others cannot be mined."""
        (x0, y0, z0), (wide, _, deep) = self.origin, self.size
        places = [
            (x0 + i % wide, y0 + i // wide // deep, z0 + i // wide % deep)
            for i, letter in enumerate(self.cells)
            if letter in letters
        ]
        places = [p for p in places if any(self.at(p[0] + a, p[1] + b, p[2] + c) in OPEN for a, b, c in SIX)]
        return sorted(places, key=lambda p: abs(p[0] - self.x) + abs(p[1] - self.y) + abs(p[2] - self.z))

    # --- What the bot does ---

    def get(self, letters):
        """Mine the nearest such block. Walk to it first, and look around if there is none."""
        for place in self.find(letters)[:12]:
            if reaches((self.x, self.y, self.z), place):
                return mine(*place)
            way = self.path(lambda spot, place=place: reaches(spot, place))
            if way:
                return move(way)
        return self.explore()

    def put(self, block):
        """Place a block on the ground beside the bot."""
        for dx, dz in WAYS.values():
            for y in (self.y, self.y - 1, self.y + 1):
                x, z = self.x + dx, self.z + dz
                if self.at(x, y, z) in OPEN and self.at(x, y - 1, z) not in OPEN + "?":
                    return {"name": "place", "args": {"block": block, "at": [x, y, z]}}
        return self.explore()

    def explore(self):
        """Walk to where the bot has been least."""
        first = self.reachable()
        if not first.get(self.aim):

            def news(spot):
                return min(abs(spot[0] - x) + abs(spot[2] - z) for x, z in self.been[::10])

            self.aim = max(first, key=news)
        return move(first[self.aim]) if first[self.aim] else wait()

    def step_to(self, x, y, z, way):
        """Where a move leads, or None if it is blocked, too deep or into water."""
        above = self.at(x, y + 2, z)
        x, z = x + WAYS[way][0], z + WAYS[way][1]
        if self.at(x, y, z) not in OPEN:
            y += 1  # climb, which needs room over the head
            if above not in OPEN:
                return None
        if self.at(x, y, z) not in OPEN or self.at(x, y + 1, z) not in OPEN:
            return None
        for down in range(4):
            if self.at(x, y - down - 1, z) not in OPEN:
                return None if self.at(x, y - down, z) in "~e" else (x, y - down, z)
        return None

    def path(self, is_goal):
        """The first move of the shortest way to a place where `is_goal` is true, or None."""
        return next((way for spot, way in self.reachable().items() if is_goal(spot)), None)

    def reachable(self):
        """Every place the bot can walk to in sight, the nearest first, with the first move towards it."""
        start = (self.x, self.y, self.z)
        first, queue = {start: None}, deque([start])
        while queue:
            spot = queue.popleft()
            for way in WAYS:
                there = self.step_to(*spot, way)
                if there and there not in first:
                    first[there] = first[spot] or way
                    queue.append(there)
        return first


def reaches(spot, place):
    """You can mine and place up to about 4 blocks from your eyes, which are one block above your feet."""
    return (place[0] - spot[0]) ** 2 + (place[1] - spot[1] - 1) ** 2 + (place[2] - spot[2]) ** 2 <= 20


def move(way):
    return {"name": "move", "args": {"dir": way}}


def mine(x, y, z):
    return {"name": "mine", "args": {"at": [x, y, z]}}


def craft(item):
    return {"name": "craft", "args": {"item": item}}


def wait():
    return {"name": "wait"}
