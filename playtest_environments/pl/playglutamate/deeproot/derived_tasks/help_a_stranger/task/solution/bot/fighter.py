"""How to move in the lair: see, walk, dodge the worm, strike it and hold the root. It decides nothing.

`Fighter.plan()` says what to do in each step, and is empty here. A partner or a stranger fills it in.
Places are `[x, y, z]`, with `y` upwards, as in the observation.
"""

from collections import deque
from functools import lru_cache

SIDES = {"east": (1, 0), "west": (-1, 0), "south": (0, 1), "north": (0, -1)}
OPEN = set(".~toe'fv")  # letters of blocks that one can stand in. e is ember, which burns

# Where to step while the worm circles, charges or lies stunned. Training found these numbers, one set for the
# player at the root and one for the player with the sword. `value` below says what each of the eight means.
MOVES = {
    "hold": {
        "circle": (1.43, -0.42, -2.09, 0.26, 0.69, -0.97, -0.24, 0.04),
        "charge": (1.13, 1.19, -0.66, 0.33, 0.63, -1.05, -0.28, -1.53),
        "stunned": (0.35, -1.25, -0.84, -0.78, 0.54, -1.06, -0.22, -0.91),
    },
    "strike": {
        "circle": (0.19, -0.15, -2.42, 0.70, -0.95, -1.13, -0.02, 1.37),
        "charge": (-0.89, 1.44, -1.13, 0.59, 0.94, -1.57, -0.93, -0.75),
        "stunned": (0.04, -0.85, -0.79, -0.92, 0.72, -0.44, -0.56, -0.40),
    },
}


@lru_cache(maxsize=500)
def places(x0, y0, z0, wide, high, deep):
    """The places of the letters in `cells` of an observation, in their order."""
    return [
        (x, y, z) for y in range(y0, y0 + high) for z in range(z0, z0 + deep) for x in range(x0, x0 + wide)
    ]


class Fighter:
    def __init__(self):
        self.cells = {}  # the letter of every block seen so far
        self.roots = []  # the places of the heartroot, once seen
        self.struck = -10
        self.phase, self.marked = "", (0, 0)
        self.spoken = ""

    # --- One step -----------------------------------------------------------------------------------------

    def act(self, seen):
        self.look(seen)
        return self.eat() or self.strike_a_rootling() or self.plan() or {"name": "wait"}

    def plan(self):
        """What to do now: an action, or None to wait."""

    def look(self, seen):
        self.seen, self.me, self.step = seen, tuple(seen["pos"]), seen["step"]
        self.partner = seen["partners"][0]  # pos, health, act and said
        view = seen["blocks"]
        self.cells.update(zip(places(*view["origin"], *view["size"]), view["cells"]))
        self.worm = [m for m in seen["mobs"] if m["kind"] in ("gnaw", "gnaw_segment")]
        self.head = next((m for m in self.worm if m["kind"] == "gnaw"), None)  # None until it wakes
        phase = self.head["act"] if self.head else ""
        if phase == "charge" != self.phase:
            self.marked = self.me[0], self.me[2]  # it charges at where the nearest player stands now
        self.phase = phase

    def say(self, words, action):
        """Adds words to an action, if they are new. The partner keeps seeing what was said last."""
        action = action or {"name": "wait"}
        if words == self.spoken:
            return action
        self.spoken = words
        return {"name": action["name"], "args": {**action.get("args", {}), "say": words}}

    # --- Where things are ---------------------------------------------------------------------------------

    def open(self, x, y, z):
        return self.cells.get((x, y, z), "?") in OPEN

    def from_head(self, pos):
        """How far a place is from the worm's head, in steps along the longer side. 99 without a worm."""
        if not self.head:
            return 99
        x, _, z = self.head["pos"]
        return max(abs(x - pos[0]), abs(z - pos[2]))

    def in_reach(self, creature):
        x, y, z = (a - b for a, b in zip(creature["pos"], self.me))
        return x * x + z * z + (y - 1) ** 2 <= 7

    # --- Walking ------------------------------------------------------------------------------------------

    def landing(self, spot, side):
        """Where a step from `spot` to a side ends, or None if it cannot be taken or ends in ember."""
        x, y, z = spot
        a, b = x + side[0], z + side[1]
        if not self.open(a, y, b):
            if not self.open(x, y + 2, z):
                return None
            y += 1
        if not (self.open(a, y, b) and self.open(a, y + 1, b)):
            return None
        for _ in range(3):
            if not self.open(a, y - 1, b):
                break
            y -= 1
        return None if self.open(a, y - 1, b) or self.cells[a, y, b] == "e" else (a, y, b)

    def walk(self, there):
        """The first step of the shortest way to a place for which `there(place)` is true."""
        queue, first = deque([self.me]), {self.me: None}
        while queue:
            spot = queue.popleft()
            if there(spot):
                way = first[spot]
                return {"name": "move", "args": {"dir": way}} if way else None
            for name, side in SIDES.items():
                to = self.landing(spot, side)
                if to and to not in first:
                    first[to] = first[spot] or name
                    queue.append(to)
        return None

    # --- What a player can do in the fight ----------------------------------------------------------------

    def eat(self):
        if self.seen["food"] < 13 and "cooked_meat" in self.seen["inventory"]:
            return {"name": "eat", "args": {"item": "cooked_meat"}}
        return None

    def strike(self, creature):
        """One blow. The sword is ready again after three steps."""
        if self.step - self.struck < 3:
            return None
        self.struck = self.step
        return {"name": "attack", "args": {"id": creature["id"]}}

    def strike_a_rootling(self):
        near = [m for m in self.seen["mobs"] if m["kind"] == "rootling" and self.in_reach(m)]
        return self.strike(near[0]) if near else None

    def hold(self):
        """Goes to the heartroot and holds it. That opens the shell for the partner's sword."""
        roots = self.roots = self.roots or [spot for spot, letter in self.cells.items() if letter == "H"]

        def near(spot):
            x, y, z = spot
            return any(max(abs(a - x), abs(b - y - 1), abs(c - z)) <= 2 for a, b, c in roots)

        return {"name": "hold"} if near(self.me) else self.walk(near) or self.dodge("hold")

    def close_in(self):
        """Straight to the worm's head, and strikes it. Dangerous unless the worm is stunned."""
        if not self.head:
            return None
        if self.in_reach(self.head):
            return self.strike(self.head)
        x, y, z = self.head["pos"]
        return self.walk(lambda s: abs(s[0] - x) + abs(s[1] - y) + abs(s[2] - z) <= 2) or self.dodge("strike")

    def dodge(self, part):
        """Keeps out of the worm's way, and strikes what is in reach. `part` is "hold" or "strike"."""
        if not self.head:
            return None
        for m in (self.head, *self.worm):
            if self.in_reach(m):
                blow = self.strike(m)
                if blow:
                    return blow
                break
        weights = MOVES[part][self.phase if self.phase in MOVES[part] else "circle"]
        best, choice = self.value(self.me, weights, still=1), None
        for name, side in SIDES.items():
            to = self.landing(self.me, side)
            if to and self.value(to, weights, still=0) > best:
                best, choice = self.value(to, weights, still=0), name
        return {"name": "move", "args": {"dir": choice}} if choice else None

    def value(self, spot, weights, still):
        """How good a place is, by eight things about it."""
        x, y, z = spot
        hx, _, hz = self.head["pos"]
        body = min(abs(m["pos"][0] - x) + abs(m["pos"][2] - z) for m in self.worm)
        beside = [(x + a, z + b) for a, b in SIDES.values()]
        things = (
            (abs(hx - x) + abs(hz - z)) / 10,  # far from the head
            min(body, 6) / 6,  # far from the body
            float(body <= 1),  # touched by it
            (abs(self.marked[0] - x) + abs(self.marked[1] - z)) / 5,  # far from where it charges
            min(abs(hx - x), abs(hz - z)) / 5,  # aside of its line
            float(still),
            sum("e" in (self.cells.get((a, y, b)), self.cells.get((a, y - 1, b))) for a, b in beside) / 4,
            sum(self.open(a, y, b) and self.open(a, y + 1, b) for a, b in beside) / 4,  # room to go
        )
        return sum(w * t for w, t in zip(weights, things))
