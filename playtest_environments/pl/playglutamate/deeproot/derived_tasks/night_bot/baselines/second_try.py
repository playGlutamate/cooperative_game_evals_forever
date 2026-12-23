"""A bot for the first night. The first try with one repair: the workbench comes along."""

from collections import deque

WAYS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPEN = ".~t'fvoe"  # letters of the blocks that you can walk through
WOOD = "LP"


class Bot:
    def __init__(self):
        self.way = "north"

    def act(self, seen):
        """Called once for each step. Returns the one thing to do now."""
        self.look(seen)
        have = seen["inventory"].get

        if not have("workbench") and not self.find("W"):
            if have("log", 0) < 3 and have("plank", 0) < 12:
                return self.get(WOOD)
            if have("plank", 0) < 12:
                return craft("plank")
            return craft("workbench")
        if not have("wood_pick"):
            if have("workbench"):
                return self.put("workbench")
            return craft("wood_pick")

        # First try: dig straight down for stone, make the pick there, then close the hole above and wait.
        if not have("stone_pick"):
            if have("stone", 0) < 4:
                if not have("workbench"):
                    return self.get("W")
                return self.dig_down()
            if not self.find("W"):
                side = [self.x + 1, self.y, self.z]
                if self.at(*side) in OPEN:
                    return {"name": "place", "args": {"block": "workbench", "at": side}}
                return {"name": "mine", "args": {"at": side}}
            return craft("stone_pick")
        if seen["step"] < 340:
            return wait()
        if self.at(self.x, self.y + 2, self.z) in OPEN:
            return {"name": "place", "args": {"block": "dirt", "at": [self.x, self.y + 2, self.z]}}
        return wait()

    def dig_down(self):
        return {"name": "mine", "args": {"at": [self.x, self.y - 1, self.z]}}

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
        """The places of all blocks with one of these letters, the nearest first."""
        (x0, y0, z0), (wide, _, deep) = self.origin, self.size
        places = [
            (x0 + i % wide, y0 + i // wide // deep, z0 + i // wide % deep)
            for i, letter in enumerate(self.cells)
            if letter in letters
        ]
        return sorted(places, key=lambda p: abs(p[0] - self.x) + abs(p[1] - self.y) + abs(p[2] - self.z))

    # --- What the bot does ---

    def get(self, letters):
        """Mine the nearest such block. Walk to it first, and look around if there is none."""
        for place in self.find(letters)[:12]:
            if reaches((self.x, self.y, self.z), place):
                return {"name": "mine", "args": {"at": list(place)}}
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
        """Walk on in one direction. Turn when it is blocked."""
        for way in [self.way, *WAYS]:
            if self.step_to(self.x, self.y, self.z, way):
                self.way = way
                return move(way)
        return wait()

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
        start = (self.x, self.y, self.z)
        first, queue = {start: None}, deque([start])
        while queue:
            spot = queue.popleft()
            if is_goal(spot):
                return first[spot]
            for way in WAYS:
                there = self.step_to(*spot, way)
                if there and there not in first:
                    first[there] = first[spot] or way
                    queue.append(there)
        return None


def reaches(spot, place):
    """You can mine and place up to about 4 blocks from your eyes, which are one block above your feet."""
    return (place[0] - spot[0]) ** 2 + (place[1] - spot[1] - 1) ** 2 + (place[2] - spot[2]) ** 2 <= 20


def move(way):
    return {"name": "move", "args": {"dir": way}}


def craft(item):
    return {"name": "craft", "args": {"item": item}}


def wait():
    return {"name": "wait"}
