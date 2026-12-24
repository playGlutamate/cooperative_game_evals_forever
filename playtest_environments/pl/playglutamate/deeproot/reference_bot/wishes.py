"""A bot whose whole plan is learned: a list of wishes, and how urgent each of them is.

It always works on the most urgent wish that is not fulfilled. Nobody tells it that a pick needs a workbench
or that iron needs a furnace: a wish that cannot be done costs time, until the bot sets it aside.

Written by hand, in `bot.py` and here: the memory, the path search, how to do each single thing, such as
felling the nearest tree, standing at a workbench or walling itself in, that a wish without success is set
aside, and that it strikes a creature within reach. Learned: what to wish for, how urgently and how much of
it, when to eat, to hide and to rest, how deep to dig for ore, and how to move in the fight with the worm.
"""

from __future__ import annotations

from typing import Any

from bot import (
    DEFAULTS,
    HARDNESS,
    HOSTILE,
    MEALS,
    NEVER,
    OPEN,
    SIDES,
    SIX,
    TALL,
    UNKNOWN,
    Act,
    Bot,
    Observation,
    Y,
    Z,
    cell,
    far,
    place,
)
from bot import TOOLS as PICKS

# Things to keep a stock of, and the largest amount worth trying.
STOCKS = {
    "log": 16, "plank": 24, "stone": 60, "coal": 32, "iron_ore": 32, "ingot": 32, "torch": 16, "food": 12,
}  # fmt: skip
TOOLS = ("wood_pick", "wood_axe", "stone_pick", "stone_axe", "stone_sword", "iron_pick", "iron_sword")
ARMOUR = ("iron_helm", "iron_plate", "iron_boots")
STATIONS = {"workbench": "W", "furnace": "F"}
DEEDS = ("shut_in_at_night", "rest", "cook", "go_below", "cut_the_galls", "fight_the_worm", "bring_it_home")
WISHES = (*STOCKS, *TOOLS, *ARMOUR, *STATIONS, *DEEDS)

NEEDS_BENCH = {*TOOLS, *ARMOUR, "furnace"}
FOUND = {"log": "LP", "stone": "s", "coal": "c", "iron_ore": "i"}

# The learned amounts, with the lowest and the highest value.
LIMITS: dict[str, tuple[float, float]] = {f"much.{name}": (1.0, float(most)) for name, most in STOCKS.items()}
LIMITS |= {
    "eat_at": (0, 18),  # eat when food falls to this
    "hide_at": (0, 18),  # wall yourself in when health falls to this and something is near
    "leave_at": (1, 20),  # health at which to come out again
    "rest_at": (0, 19),  # the wish to rest is open while health is not above this
    "fight_range": (0, 10),  # stop working when an enemy is this close
    "mine_depth": (4, 30),  # the level at which to look for ore
    "take_along": (-3.0, 3.0),  # above 0 it takes the workbench and the furnace along
}
FIGHT = tuple(name for name in DEFAULTS if "." in name)
PICKS_AND_AXES = ("iron_pick", "stone_pick", "wood_pick", "stone_axe", "wood_axe")
APART = [[abs(a - b) for b in range(64)] for a in range(64)]
STONE = ord("s")
PATIENCE, VAIN, SET_ASIDE = 8, 250, 300  # steps


def in_order(plan: dict[str, float]) -> list[str]:
    """The most urgent first. A wish at 0 is not on the list."""
    return sorted((w for w in WISHES if plan[f"wish.{w}"] > 0), key=lambda w: -plan[f"wish.{w}"])


class Wisher(Bot):
    def __init__(self, params: dict[str, float]) -> None:
        super().__init__(params)
        self.order = in_order(self.p)
        self.full = dict.fromkeys(STOCKS, False)
        self.aside: dict[str, int] = {}  # wishes that could not be done, and until when they wait
        self.tries: dict[str, int] = {}
        self.was_below = False
        self.view: Any = None
        self.tools: list[bool] = []
        self.air = 0  # how many blocks of air the map has
        self.near: dict[tuple[str, int, int], list[int]] = {}  # what `find` has found from here
        self.near_at = (-1, 0)
        self.places: dict[str, list[int]] = {}  # where each kind of block is, until the map changes
        self.gains: dict[str, tuple[int, int]] = {}  # stock: how much, and steps since there was more
        self.refusals: dict[str, dict[str, int]] = {}  # wish: what the game said was missing, and how much
        self.searched: tuple[str, int] = ("", 0)
        self.search_again = 0
        self.looked_at = 0  # places, in all searches so far

    # --- The same as in `bot.py`, but faster --------------------------------------------------------------

    def look(self, o: Observation) -> None:
        """Only the rows of the map that have changed are written."""
        self.o, self.inv = o, o["inventory"]
        x, y, z = o["pos"]
        self.me, self.y, self.step = cell(x, y, z), y, o["step"]
        view, tools = o["blocks"], [n in self.inv for n in PICKS_AND_AXES]
        if view != self.view:
            self.view = view
            (x0, y0, z0), (wide, high, deep) = view["origin"], view["size"]
            cells, at, world, changed = view["cells"].encode(), 0, self.map, False
            for level in range(y0, y0 + high):
                for i in range(cell(x0, level, z0), cell(x0, level, z0 + deep), Z):
                    new, old = cells[at : at + wide], world[i : i + wide]
                    if new != old:
                        self.air += new.count(b".") - old.count(b".")
                        world[i : i + wide], changed = new, True
                    at += wide
            if changed:
                self.places.clear()
                self.near.clear()
        if tools != self.tools:
            self.tools, self.costs = tools, self.prices()
        self.enemies = [m for m in o["mobs"] if m["kind"] in HOSTILE]
        spot = (x // 6, y // 8, z // 6)
        self.seen[spot] = self.seen.get(spot, 0) + 1

    def prices(self) -> list[int]:
        """The steps that each kind of block takes to mine with the tools at hand."""
        costs = [NEVER] * 256
        for code in OPEN:
            costs[code] = 0
        for letter, (hard, kind, tier) in HARDNESS.items():
            speed, have = 1, 0
            for name, level, fast in PICKS.get(kind, ()):
                if name in self.inv:
                    speed, have = fast, level
                    break
            if have >= tier:
                costs[ord(letter)] = -(-hard // speed)
        costs[UNKNOWN] = int(self.p["unknown_cost"])
        return costs

    def act(self, observation: Observation) -> Act:
        self.look(observation)
        now = (self.me, self.air, len(self.inv), sum(self.inv.values()))
        self.stuck = self.stuck + 1 if now == self.before else 0
        self.before = now
        act = self.survive() or self.plan()
        if self.stuck >= 30 and self.doing != "bloom" and not self.hiding:
            return self.shake()
        return act or {"name": "wait"}

    def everywhere(self, letter: str) -> list[int]:
        if letter not in self.places:
            found, i = [], self.map.find(letter.encode())
            while i >= 0:
                found.append(i)
                i = self.map.find(letter.encode(), i + 1)
            self.places[letter] = found
        return self.places[letter]

    # --- The plan ---------------------------------------------------------------------------------------

    def plan(self) -> Act | None:
        if self.planted:
            return self.say("bloom", self.watch())
        self.was_below = self.was_below or self.y < 14
        if self.o["food"] == 0:
            self.refusals["to live"] = {"food": 1}
        for wish in self.order:
            if self.aside.get(wish, 0) > self.step or self.fulfilled(wish):
                continue
            if wish in STOCKS and self.in_vain(wish):
                self.give_up(wish)
                continue
            act = self.work_on(wish)
            if act is None or self.hopeless(wish, act):
                self.tries[wish] = self.tries.get(wish, 0) + 1
                if self.tries[wish] >= PATIENCE:
                    self.give_up(wish)
            else:
                self.tries[wish] = 0
            return self.say(wish, act)
        return self.say("nothing", None)

    def in_vain(self, stock: str) -> bool:
        """Whether it has worked on this stock for a long time without getting any more of it."""
        have, (before, worked) = self.held(stock), self.gains.get(stock, (0, 0))
        self.gains[stock] = (have, 0 if have > before else worked + 1)
        if worked < VAIN:
            return False
        self.gains[stock] = (have, 0)
        if stock in ("coal", "iron_ore"):
            self.refusals.setdefault(stock, {})["mine_depth"] = 1  # nothing there
        return True

    def give_up(self, wish: str) -> None:
        self.aside[wish], self.tries[wish] = self.step + SET_ASIDE, 0
        self.path = []
        for missing in self.refusals.get(wish, {}):  # so there was too little of it after all
            if missing in self.full:
                self.full[missing] = False

    def hopeless(self, wish: str, act: Act) -> bool:
        """The engine has just refused this very action."""
        said = self.o["message"]
        if act["name"] != "craft" or not said.startswith(f"{act['args']['item']} needs "):
            return False
        for part in said.split(" needs ")[1].split(", "):
            number, _, rest = part.partition(" ")  # "4 ingot", or "a workbench within 4 blocks"
            self.refusals.setdefault(wish, {})[rest.split()[0]] = int(number) if number.isdigit() else 1
        return True

    def held(self, stock: str) -> int:
        return sum(self.count(n) for n in MEALS) if stock == "food" else self.count(stock)

    def fulfilled(self, wish: str) -> bool:
        if wish in STOCKS:
            # A stock that was full once counts as full until something cannot be made.
            if not self.full[wish] and self.held(wish) >= int(self.p[f"much.{wish}"]):
                self.full[wish] = True
                self.aside.clear()  # what could not be done before may be possible now
            return self.full[wish]
        if wish in STATIONS:
            return bool(self.count(wish) or self.find(STATIONS[wish]))
        if wish in ARMOUR:
            return wish in self.o["worn"]
        if wish in TOOLS:
            return self.count(wish) > 0
        seed = self.count("heartseed") > 0
        return {
            "shut_in_at_night": 0.25 <= self.o["day"] < 0.75,
            "rest": self.o["health"] > self.p["rest_at"] or self.o["food"] < 12,
            "cook": not self.count("meat") or self.y < 14,
            "go_below": self.y < 14 or seed,
            "cut_the_galls": self.o["galls_left"] == 0,
            "fight_the_worm": seed,
            "bring_it_home": not seed,
        }[wish]

    def work_on(self, wish: str) -> Act | None:
        if wish in FOUND:
            return self.collect(FOUND[wish], None if wish in ("log", "stone") else int(self.p["mine_depth"]))
        if wish == "food":
            return self.feed()
        if wish in ("plank", "torch", "workbench"):
            return self.craft(wish)
        if wish in NEEDS_BENCH:
            return self.at("workbench") or self.craft(wish)
        match wish:
            case "ingot":
                return self.at("furnace") or self.craft(wish)
            case "cook":
                return self.at("furnace") or self.craft("cooked_meat")
            case "shut_in_at_night" | "rest":
                self.path, self.stuck = [], 0
                return self.bunker() or {"name": "wait"}
            case "go_below":
                return self.pack_up() or self.down_the_root()
            case "cut_the_galls":
                return self.collect("G", 5) if self.y < 14 else None
            case "fight_the_worm":
                if any(m["kind"] == "gnaw" for m in self.o["mobs"]):
                    return self.fight()
                return self.explore(5) if self.y < 14 and self.o["galls_left"] == 0 else None
            case _:
                return self.home()

    def search(self, goals: Any, guess: Any, limit: int = 3000) -> list[int]:
        """The same search from the same place would find the same, so it is not made again for a while."""
        same = (self.goal_name, self.me)
        if same == self.searched and self.step < self.search_again:
            return []
        self.searched, self.search_again = same, self.step + 25
        # Thinking is paid for, so that a senseless plan cannot make a game slow. A step earns 30 places.
        ready = min(limit, 6000 + 30 * self.step - self.looked_at)
        if ready < 200:
            return []

        def goal(c: int) -> bool:
            self.looked_at += 1
            return bool(goals(c))

        known: dict[int, int] = {}

        def guessed(c: int) -> int:
            if c not in known:
                known[c] = guess(c)
            return known[c]

        return super().search(goal, guessed, ready)

    def find(self, letters: str, low: int = 1, high: int = TALL - 1) -> list[int]:
        """The nearest first. It is the same as before until the bot moves or the map changes."""
        now = (self.me, len(self.avoid))
        if now != self.near_at:
            self.near_at = now
            self.near.clear()
        asked = (letters, low, high)
        if asked in self.near:
            return self.near[asked]
        found = self.stone(low, high) if letters == "s" else []
        left = [c for c in found if self.avoid.get(c, 0) <= self.step]
        if not left:
            start, stop = low * Y, (high + 1) * Y
            found = [c for letter in letters for c in self.everywhere(letter) if start <= c < stop]
            left = [c for c in found if self.avoid.get(c, 0) <= self.step]
        dx, dy, dz = APART[self.me & 63], APART[self.me >> 12], APART[self.me >> 6 & 63]
        left.sort(key=lambda c: dx[c & 63] + dz[c >> 6 & 63] + dy[c >> 12])
        if self.avoid.keys().isdisjoint(found):
            self.near[asked] = left
        return left

    def stone(self, low: int, high: int) -> list[int]:
        """Stone is everywhere, so only what is near is looked at."""
        x, z = self.me & 63, self.me >> 6 & 63
        left, wide, found = max(0, x - 5), min(63, x + 5) - max(0, x - 5) + 1, []
        for y in range(max(low, self.y - 5), min(high, self.y + 6) + 1):
            for row in range(max(0, z - 5), min(63, z + 5) + 1):
                start = cell(left, y, row)
                line = self.map[start : start + wide]
                if STONE in line:
                    found += [start + i for i, c in enumerate(line) if c == STONE]
        return found

    # --- How to do single things ------------------------------------------------------------------------

    def collect(self, letters: str, level: int | None) -> Act | None:
        """Mine what was felt already, or go and look for it."""
        act = self.pack_up()
        if act:
            return act
        if self.torch_here():
            return self.torch_here()
        found = self.find(letters, 1, 13) if letters == "G" else self.find(letters)
        if found and all(self.costs[self.map[t]] >= 10**6 for t in found[:12]):
            return None  # no tool for it
        return self.gather(letters) or self.explore(level)

    def torch_here(self) -> Act | None:
        if self.y < 24 and self.count("torch") and self.step - self.last_torch >= self.p["torch_every"]:
            for s in SIDES:
                c = self.me + s
                if self.map[c] == ord(".") and not self.is_open(c - Y):
                    self.last_torch = self.step
                    return {"name": "place", "args": {"block": "torch", "at": place(c)}}
        return None

    def pack_up(self) -> Act | None:
        return self.pack() if self.p["take_along"] > 0 else None

    def at(self, station: str) -> Act | None:
        """None once it stands within reach, or if there is none at all."""
        if not self.count(station) and not self.find(STATIONS[station]):
            return None
        return self.station(station, STATIONS[station])

    def down_the_root(self) -> Act | None:
        """Along the living root, from the sapling down."""
        reached = self.o["milestones"]
        if "rootworld" in reached or self.was_below:
            return self.explore(5)
        act = self.follow_the_root()
        # Without a pick that cuts deeprock the way ends above it.
        return None if act is None or (self.y <= 17 and self.costs[ord("D")] >= 10**6) else act

    def follow_the_root(self) -> Act | None:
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
