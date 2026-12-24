"""Plays Deeproot on an island whose rules it does not know. `skills.py` is the bot for the normal game.

`Planner` works backwards from what it wants next: what goes into it, and what goes into that. What it
believes about the rules stands in `use`, `meals` and `hard`. `Bot` finds that out: it tests a new recipe
with one of each material, reads what the game says about it, and only then puts in more.
"""

from __future__ import annotations

from typing import Any

import skills
from skills import AIR, MEALS, SIDES, SURFACE, TALL, Y, place

type Act = dict[str, Any]

SOFT = ("plank", "log", "dirt")
ANY = ("stone", "plank", "log", "coal", "dirt")
FUEL = ("coal", "log", "plank")
# What can be the main material of each thing, the most it takes, what else can go in, and the most of that.
CAN_BE: dict[str, tuple[tuple[str, ...], int, tuple[str, ...], int]] = {
    "plank": (("log",), 2, (), 0),
    "workbench": (("plank", "log"), 8, (), 0),
    "wood_pick": (("plank", "log"), 6, SOFT, 3),
    "wood_axe": (("plank", "log"), 6, SOFT, 3),
    "stone_pick": (("stone",), 6, SOFT, 3),
    "stone_axe": (("stone",), 6, SOFT, 3),
    "stone_sword": (("stone",), 6, SOFT, 3),
    "furnace": (("stone",), 14, SOFT, 4),
    "torch": (("coal",), 1, ("log", "plank"), 2),
    "cooked_meat": (("meat",), 1, FUEL, 2),
    "ingot": (("iron_ore",), 1, FUEL, 2),
    "iron_pick": (("ingot",), 7, ANY, 3),
    "iron_sword": (("ingot",), 7, ANY, 3),
    "iron_helm": (("ingot",), 7, ANY, 3),
    "iron_plate": (("ingot",), 7, ANY, 3),
    "iron_boots": (("ingot",), 7, ANY, 3),
}
STATION = {
    "plank": "",
    "workbench": "",
    "torch": "",
    "cooked_meat": "furnace",
    "ingot": "furnace",
}  # or the bench
IRON = ("iron_sword", "iron_plate", "iron_helm", "iron_boots", "iron_pick")
LETTER = {"coal_ore": "c", "iron_ore": "i", "deeprock": "D", "gall": "G"}
FIRST = (
    "meat",
    "iron_ore",
    "ingot",
    "plank",
    "coal",
    "stone",
    "log",
    "dirt",
)  # a later one is lost to an earlier


class Planner(skills.Bot):
    """Everything but the finding out. `use` says what it believes that a recipe takes."""

    def __init__(self) -> None:
        super().__init__()
        self.meals = dict(MEALS)
        self.hard = dict(skills.HARDNESS)
        self.last: tuple[Act, int] | None = None
        self.eaten: set[str] = set()
        self.more: dict[str, int] = {}  # stone and dirt to gather, once it has begun
        self.smelting = False

    def use(self, item: str) -> dict[str, int]:
        raise NotImplementedError

    def told(self, item: str, use: dict[str, int], parts: list[str]) -> None:
        """The game's words about a craft that was spoiled."""

    def made(self, item: str, use: dict[str, int]) -> None:
        """It worked."""

    def ingots(self, item: str) -> int:
        return self.use(item).get("ingot", 0)

    # --- One step ---------------------------------------------------------------------------------------

    def act(self, observation: dict[str, Any]) -> Act:
        if self.last:
            self.learn(*self.last, observation)
        skills.MEALS, skills.HARDNESS = self.meals, self.hard
        try:
            action = super().act(observation)
        finally:
            skills.MEALS, skills.HARDNESS = MEALS, HARDNESS
        if action["name"] == "craft":
            item = action["args"]["item"]
            action = {"name": "craft", "args": {"item": item, "use": dict(self.use(item))}}
        self.last = action, observation["food"]
        return action

    def learn(self, action: Act, food: int, now: dict[str, Any]) -> None:
        said, args = now["message"], action.get("args") or {}
        if action["name"] == "craft":
            if " spoiled: " in said:
                self.told(args["item"], args["use"], said.split(" spoiled: ")[1].split(", "))
            elif not said:
                self.made(args["item"], args["use"])
        if action["name"] == "eat":
            if "made you ill" in said:
                self.meals.pop(args["item"], None)
            elif not said and args["item"] not in self.eaten:
                self.eaten.add(args["item"])
                self.meals[args["item"]] = max(1, now["food"] - food)
        if "pick is too weak" in said:
            letter = LETTER[said.split(":")[0]]
            hardness, kind, tier = self.hard[letter]
            best = next(
                (n for n, name in ((3, "iron"), (2, "stone")) if f"{name}_pick" in now["inventory"]), 1
            )
            self.hard[letter] = hardness, kind, max(tier, best + 1)
            self.path = []

    # --- Getting things ---------------------------------------------------------------------------------

    def get(self, item: str, n: int, deep: int = 0) -> Act | None:
        """The next action towards so many of this, or None once they are there."""
        if item in ("stone", "dirt"):  # paths use these up, so it fetches some more than asked for
            if self.count(item) < n:
                self.more[item] = n + 10
            elif self.count(item) >= self.more.get(item, 0):
                self.more.pop(item, None)
            n = max(n, self.more.get(item, 0))
        if self.count(item) >= n or deep > 6:
            return None
        level = int(self.p["mine_depth"])
        match item:
            case "log":
                return self.pack() or self.gather("LP") or self.explore(None)
            case "dirt":
                return self.gather("dg") or self.explore(None)
            case "stone":
                return self.pack() or self.gather("s", 17) or self.explore(level)
            case "coal" | "iron_ore":
                return self.pack() or self.gather(item[0]) or self.explore(level)
            case "meat":
                return self.feed()
        use = self.use(item)
        for name in sorted(use, key=FIRST.index):
            if self.count(name) < use[name]:
                return self.get(name, use[name], deep + 1)
        station = STATION.get(item, "workbench")
        act = self.beside(station) if station else None
        return act or self.craft(item)

    def beside(self, station: str) -> Act | None:
        letter = "F" if station == "furnace" else "W"
        if not self.count(station) and not self.find(letter):
            return self.get(station, 1)
        return self.station(station, letter)

    def feed(self) -> Act | None:
        """Like the normal one, but it does not look for what makes ill."""
        if self.y < 14 and "glowcap" in self.meals:
            act = self.gather("o", 1, 13)
            if act:
                return act
        mobs, y, find = self.o["mobs"], self.y, self.find
        if "meat" not in self.meals:
            self.o["mobs"] = [m for m in mobs if m["kind"] != "puffling"]
        if "berry" not in self.meals:
            self.find = lambda letters, *band: [] if letters == "b" else find(letters, *band)  # type: ignore
        self.y = max(y, 14)
        try:
            return super().feed()
        finally:
            self.o["mobs"], self.y = mobs, y
            self.__dict__.pop("find", None)

    # --- The plan ---------------------------------------------------------------------------------------

    def plan(self) -> Act | None:
        have = self.count
        if self.o["food"] <= self.p["hunt_at"] and not any(have(name) for name in self.meals):
            return self.say("feed", self.feed())
        if not have("wood_pick") and not have("stone_pick"):
            return self.say("wood_pick", self.get("wood_pick", 1))
        if not have("stone_pick"):
            return self.say("stone_pick", self.get("stone_pick", 1))
        if not have("stone_sword") and not have("iron_sword"):
            return self.say("stone_sword", self.get("stone_sword", 1))
        if len(self.o["worn"]) < 3 or not have("iron_pick") or not have("iron_sword"):
            return self.say("iron", self.iron())
        if self.planted:
            return self.say("bloom", self.watch())
        if have("heartseed"):
            return self.say("home", self.home())
        if any(m["kind"] == "gnaw" for m in self.o["mobs"]):
            return self.say("boss", self.fight())
        return self.say("descend", self.descend())

    def iron(self) -> Act | None:
        """Everything made of iron. The ore for all of it is gathered first, and then smelted at once."""
        have = self.count
        left = [item for item in IRON if item not in self.o["worn"] and not have(item)]
        need = sum(self.ingots(item) for item in left) + 1
        got, fuel = have("ingot"), self.use("ingot")
        if self.y < SURFACE and have("torch") and self.step - self.last_torch >= self.p["torch_every"]:
            for side in SIDES:
                c = self.me + side
                if self.map[c] == AIR and not self.is_open(c - Y):
                    self.last_torch = self.step
                    return {"name": "place", "args": {"block": "torch", "at": place(c)}}
        meals = sum(have(name) * feeds for name, feeds in self.meals.items()) / 8
        self.stocked = self.stocked or meals >= self.p["larder"] or self.y < SURFACE or self.step > 700
        herd = any(m["kind"] == "puffling" for m in self.o["mobs"])
        if not self.stocked and (herd or self.find("b", SURFACE)):
            return self.feed()
        if have("stone") < 14 or "stone" in self.more:
            act = self.get("stone", 24)
            if act:
                return act
        ore = got + have("iron_ore")
        self.smelting = ore >= need or (self.smelting and ore > 0)
        if self.smelting:
            if have("iron_ore") and got < need:
                act = self.get("ingot", got + 1)
                if act:
                    return act
            for item in left:
                if got >= self.ingots(item):
                    return self.get(item, 1)
            self.smelting = False
        for name, n in fuel.items():
            wanted = min(24, n * (need - got))
            if name in ("log", "plank") and have(name) < wanted:
                return self.get(name, wanted)
        top = TALL - 1 if 0.25 <= self.o["day"] < 0.72 else 22
        act = self.pack() or self.gather("i", 1, top)
        if act is None and have("coal") < fuel.get("coal", 0) * (need - got) + 3:
            act = self.gather("c", 1, top)
        return act or self.explore(int(self.p["mine_depth"]))

    def descend(self) -> Act | None:
        """Cooks if it has all that this takes. Then down, as in the normal game."""
        if self.count("meat") and self.y >= 16 and "cooked_meat" in self.meals and self.find("F"):
            use = self.use("cooked_meat")
            if all(self.count(name) >= n for name, n in use.items()):
                return self.station("furnace", "F") or self.craft("cooked_meat")
        inventory = self.inv
        if self.y >= 16 or "meat" not in self.meals:
            self.inv = {name: n for name, n in inventory.items() if name != "meat"}
        try:
            return super().descend()
        finally:
            self.inv = inventory


HARDNESS = dict(skills.HARDNESS)


class Bot(Planner):
    def __init__(self) -> None:
        super().__init__()
        self.known: dict[str, dict[str, int]] = {}  # recipes that worked
        self.takes: dict[str, dict[str, int]] = {}  # materials that belong in, and an amount that is enough
        self.never: dict[str, set[str]] = {}  # materials that do not
        self.incomplete: dict[str, bool] = {}  # whether something was still missing at the last try

    def ingots(self, item: str) -> int:
        return super().ingots(item) if item in self.known or self.takes.get(item) else 6

    def use(self, item: str) -> dict[str, int]:
        if item in self.known:
            return self.known[item]
        main, _, also, _ = CAN_BE[item]
        takes, never = self.takes.get(item, {}), self.never.get(item, set())
        if takes and not self.incomplete[item]:
            return takes
        # A test, with one of each that it could be and that is at hand.
        open_ones = [name for name in dict.fromkeys(main + also) if name not in never and name not in takes]
        at_hand = [name for name in open_ones if self.count(name)]
        test = [*takes, *[name for name in main if name not in never][:1], *at_hand]
        if takes and not at_hand:
            test += open_ones[:1]
        return dict.fromkeys(test, 1)

    def told(self, item: str, use: dict[str, int], parts: list[str]) -> None:
        main, most, _, most_also = CAN_BE[item]
        never, takes = self.never.setdefault(item, set()), self.takes.setdefault(item, {})
        never |= {part.split()[0] for part in parts if part.endswith("has no place in it")}
        too_little = {part.split()[-1] for part in parts if part.startswith("too little")}
        self.incomplete[item] = "something is missing" in parts
        for name in use.keys() - never:
            takes[name] = (most if name in main else most_also) if name in too_little else use[name]

    def made(self, item: str, use: dict[str, int]) -> None:
        self.known.setdefault(item, use)
