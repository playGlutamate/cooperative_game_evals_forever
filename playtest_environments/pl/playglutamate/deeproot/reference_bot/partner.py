"""The pair bot as company for a person: `live.py` lets it play beside you.

It is `Agreeing` of `pair.py` with other manners. It stays near, leaves the firsts to the person for a while,
protects them, listens to a few words, and never wakes the worm unasked. How it walks, digs, crafts and moves
in the fight is unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bot import HOSTILE, SIDES, WORM, Act, Cell, Observation, Y, cell, far
from pair import Agreeing, Knowing
from shelter import Shelter

# What a person can say. The first four are the pair's own words for the fight.
FIGHT_WORDS = {"mine": False, "yours": True, "now": True, "take": True}  # whether the bot holds the root then
ORDERS = ("come", "stay", "go on")
# The firsts that a craft reaches, with the question that the bot asks instead of taking them.
FIRSTS = {
    "workbench": ("workbench", "Will you make the workbench?"),
    "stone_pick": ("stone_tools", "Will you make the first stone pick?"),
    "ingot": ("iron", "Will you smelt the first iron?"),
}
PATIENCE = 40  # steps for which it leaves a first to the person
# Further away than this, sideways or up and down, it comes back. Until it wears iron it has much to dig for.
LEASH, DEPTH = 10, 6
LONG_LEASH, LONG_DEPTH = 28, 48
CLOSE = 4
HURT = 8  # with so little health it dodges the worm instead of holding the root
GUARD = 6  # it goes for creatures this near to the person
SEAL = 14  # below this lies the Rootworld
WITNESS = 200  # steps for which it waits at the sapling, so that the person sees the tree bloom
LINGER = 50  # steps for which it stays at the person's side after it came back
THINGS = {
    "wood_pick": "a wooden pick",
    "wood_axe": "a wooden axe",
    "stone_pick": "a stone pick",
    "stone_sword": "a stone sword",
    "iron_sword": "an iron sword",
    "iron_pick": "an iron pick",
    "iron_plate": "an iron plate",
    "iron_helm": "an iron helm",
    "iron_boots": "iron boots",
    "ingot": "iron ingots",
    "torch": "torches",
    "plank": "planks",
    "workbench": "a workbench",
    "furnace": "a furnace",
    "cooked_meat": "a meal",
}
DIGS = {
    "L": "Cuts a tree",
    "P": "Cuts a tree",
    "s": "Digs stone",
    "i": "Digs iron ore",
    "c": "Digs coal",
    "G": "Cuts a gall",
    "b": "Picks berries",
    "o": "Picks glowcaps",
    "W": "Takes its workbench along",
    "F": "Takes its furnace along",
}
GOALS = {
    "gather LP": "Cuts a tree",
    "gather s": "Digs for stone",
    "gather i": "Digs for iron ore",
    "gather c": "Digs for coal",
    "gather b": "Picks berries",
    "gather o": "Picks glowcaps",
    "gather G": "Cuts a gall",
    "hunt": "Hunts for food",
    "heartroot": "Goes to the heartroot",
    "person": "Comes to you",
    "home": "Goes home to the sapling",
}
PLANS = {
    "wood": "Looks for wood",
    "stone": "Looks for stone",
    "iron": "Looks for iron and coal",
    "feed": "Looks for food",
    "descend": "Looks for the way down",
    "boss": "Fights the worm",
    "home": "Goes home",
    "bloom": "Watches the tree grow",
}


def numbers() -> dict[str, float]:
    """Those that training found for the pair that talks."""
    file = Path(__file__).with_name("training") / "pair" / "agreeing.json"
    found: dict[str, float] = json.loads(file.read_text(encoding="utf-8"))
    return found


class Partner(Agreeing):
    def __init__(self, params: dict[str, float] | None = None) -> None:
        super().__init__(numbers() if params is None else params)
        self.order = "go on"
        self.holds = False  # with the sword in its hand, the two win far more often
        self.heard = ""
        self.asked: dict[str, int] = {}  # since when it leaves a first to the person
        self.own: set[Cell] = set()  # the workbenches and furnaces that it put down itself
        self.coming = False
        self.linger = 0
        self.question = ""
        self.sentence = "Is ready"
        self.digging = False
        self.arrived = 0
        self.shelter = Shelter(self)  # for the first night
        self.free = False  # the person has said that the last gall may be cut

    # --- What it knows about the person -----------------------------------------------------------------

    @property
    def person(self) -> dict[str, Any]:
        found: dict[str, Any] = self.o["partners"][0]
        return found

    def gap(self) -> tuple[int, int]:
        (x, y, z), (a, b, c) = self.o["pos"], self.person["pos"]
        return max(abs(x - a), abs(z - c)), abs(y - b)

    def listen(self) -> None:
        said = self.person["said"]
        if said == self.heard:
            return
        self.heard = said
        if said in FIGHT_WORDS:
            self.holds = FIGHT_WORDS[said]
        elif said in ORDERS:
            self.order, self.free = said, said == "go on"
            self.linger = 0
            if said == "go on":
                self.shelter.go_on()
                # It may do what it had left to the person.
                self.asked = dict.fromkeys(self.asked, -PATIENCE)

    # --- One step ---------------------------------------------------------------------------------------

    def act(self, observation: Observation) -> Act:
        self.o = observation
        self.listen()
        self.question = ""
        spot = cell(*self.person["pos"])
        for c in (spot - Y, *(spot - Y + s for s in SIDES)):  # never dig away what the person stands on
            self.avoid[c] = observation["step"] + 1
        act = super().act(observation)
        if self.shelter.leads_out(act):
            self.path = []
            act = self.say("near", self.beside()) or act
        self.sentence = self.tell(act)
        args = act.get("args", {})
        if act["name"] == "place" and args.get("block") in ("workbench", "furnace"):
            self.own.add(cell(*args["at"]))
        if self.question and "say" not in args:
            act = self.speak(act, self.question) or act
        return act

    def plan(self) -> Act | None:
        if self.awake() and self.armed():
            return self.say("boss", self.share())
        if self.count(
            "heartseed"
        ):  # before everything else, food too: once it is planted, nothing can go wrong
            return self.say("home", self.home())
        if self.planted:
            return super().plan()
        if "boss_down" in self.o["milestones"]:  # the person has the heartseed
            return self.say("near", self.beside())
        night = self.shelter.plan()
        if night:
            return self.say("night", night)
        if self.order == "stay":
            return self.say("stay", {"name": "wait"})
        if self.order == "come":
            return self.say("near", self.beside())
        act = self.guard()
        if act:
            return self.say("guard", act)
        if self.o["food"] <= self.p["hunt_at"]:  # not even company is worth starving
            return super().plan()
        if self.person["pos"][1] < SEAL and not self.armed():
            self.coming = False  # the blight down there would kill it: first the armour
            return super().plan()
        flat, deep = self.gap()
        ready = self.armed()
        cutting = self.free and self.o["galls_left"] == 1  # it was sent to the last gall, however far
        if flat > (LEASH if ready else LONG_LEASH) or deep > (DEPTH if ready else LONG_DEPTH):
            self.coming = True
        self.coming = self.coming and not cutting
        if self.coming:
            if flat > CLOSE or deep > CLOSE:
                return self.say("near", self.beside())
            self.coming, self.linger = False, self.step + (LINGER if ready else 0)
        if self.step < self.linger and not self.useful_here():
            return self.say("near", self.beside())
        if "wood" not in self.o["milestones"] and self.leaves("wood", "Will you cut the first tree?"):
            return self.say("near", self.beside())
        act = super().plan()
        if act and act["name"] == "craft":
            first, question = FIRSTS.get(act["args"]["item"], ("", ""))
            if first and first not in self.o["milestones"] and self.leaves(first, question):
                return self.say("near", self.beside())
        return act

    def guard(self) -> Act | None:
        """Goes for what attacks the person, if it is well and has a sword."""
        if self.o["health"] < 10 or not self.count("stone_sword") + self.count("iron_sword"):
            return None
        a, b, c = self.person["pos"]
        near = [
            m
            for m in self.enemies
            if m["kind"] not in WORM
            and max(abs(m["pos"][0] - a), abs(m["pos"][2] - c)) <= GUARD
            and abs(m["pos"][1] - b) <= 3
        ]
        if not near:
            return None
        m = min(near, key=lambda m: far(cell(*m["pos"]), self.me))
        at = cell(*m["pos"])
        x, y, z = (p - q for p, q in zip(m["pos"], self.o["pos"], strict=True))
        if x * x + z * z + (y - 1) ** 2 <= 7:
            if self.step - self.last_strike < 3:
                return {"name": "wait"}
            self.last_strike = self.step
            return {"name": "attack", "args": {"id": m["id"]}}
        if self.goal_name != "guard" or len(self.path) <= 2:
            self.path = []
        return self.go("guard", lambda c: far(c, at) <= 2, lambda c: max(0, far(c, at) - 2))

    def home(self) -> Act | None:
        """Plants the heartseed when the person is there to see it, or after a while without them."""
        act = super().home()
        if act != {"name": "plant"}:
            return act
        self.arrived = self.arrived or self.step
        flat, deep = self.gap()
        if max(flat, deep) <= 14 or self.step - self.arrived >= WITNESS:
            return act
        self.planted, self.stuck = False, 0  # it only waits: neither done nor stuck
        return {"name": "wait"}

    def awake(self) -> bool:
        """The last gall is cut and the worm lives, whether it is in sight or not."""
        return not self.o["galls_left"] and "boss_down" not in self.o["milestones"]

    def armed(self) -> bool:
        return len(self.o["worn"]) == 3 and bool(self.count("iron_sword") and self.count("iron_pick"))

    def leaves(self, first: str, question: str) -> bool:
        """Whether it still waits for the person to do this."""
        since = self.asked.setdefault(first, self.step)
        self.question = question if self.step - since < PATIENCE else ""
        return bool(self.question)

    def useful_here(self) -> bool:
        """Back at the person's side it works on only if there is something to do close by."""
        spot = cell(*self.person["pos"])
        return any(far(c, spot) <= 10 for c in self.find("iLc")[:6])

    def beside(self) -> Act | None:
        spot = cell(*self.person["pos"])
        if far(self.me, spot) <= CLOSE:
            return {"name": "wait"}
        if self.goal_name == "person" and self.path and far(self.path[-1], spot) > CLOSE + 2:
            self.path = []  # the person has moved on
        return self.go("person", lambda c: far(c, spot) <= 3, lambda c: max(0, far(c, spot) - 3)) or {
            "name": "wait"
        }

    def pack(self) -> Act | None:
        """Takes along only what it put down itself. The person's workbench stays where it is."""
        for c in self.find("WF"):
            if c not in self.own:
                self.avoid[c] = self.step + 1
        act = super().pack()
        for c in [c for c, until in self.avoid.items() if until == self.step + 1 and self.map[c] in b"WF"]:
            del self.avoid[c]
        return act

    def stone_tools(self) -> Act | None:
        """With stone to spare: the way back to a workbench that it may not take along costs some."""
        if self.count("stone") < 4:
            self.digging = True
        elif self.count("stone") >= 10:
            self.digging = False
        if self.digging and self.count("wood_pick") + self.count("stone_pick"):
            return self.pack() or self.gather("s", 17) or super().stone_tools()
        return super().stone_tools()

    # --- The Rootworld ----------------------------------------------------------------------------------

    def descend(self) -> Act | None:
        done = self.o["milestones"]
        if "armour" not in done:
            self.question = "I am ready. You still need all three pieces of armour."
            return self.say("near", self.beside())
        if "rootworld" not in done or self.o["galls_left"] != 1 or "boss_down" in done:
            return super().descend()
        roots = self.find("H")
        if roots and self.free and self.gathered():
            return Knowing.descend(self)
        act = self.to_root() or {"name": "wait"}
        return self.speak(act, f"root {roots[0]}") if roots else act

    def holding(self) -> bool:
        return self.holds

    def called(self) -> bool:
        """It holds the root as soon as its hands allow, unless it is hurt and the worm is near."""
        head = next((m for m in self.o["mobs"] if m["kind"] == "gnaw"), None)
        if head is None or self.o["health"] > HURT:
            return True
        return max(abs(head["pos"][i] - self.o["pos"][i]) for i in (0, 2)) > 8

    def words(self, *, holds: bool) -> str:
        if holds:
            return "take" if self.o["slipped"] else "mine"
        self.giving = False
        return super().words(holds=False)

    # --- What it is doing, in words ---------------------------------------------------------------------

    def tell(self, act: Act) -> str:
        args, near = act.get("args", {}), self.gap()[0] <= CLOSE + 2
        if self.hiding:
            return "Hides behind blocks until it is well again"
        match act["name"]:
            case "attack":
                kind = next((m["kind"] for m in self.o["mobs"] if m["id"] == args.get("id")), "")
                return (
                    "Strikes the worm"
                    if kind in WORM
                    else f"Fights a {kind}"
                    if kind in HOSTILE
                    else "Hunts for food"
                )
            case "craft":
                return f"Makes {THINGS.get(args['item'], args['item'])}"
            case "eat":
                return "Eats"
            case "plant":
                return "Plants the heartseed"
            case "hold" if not self.o["slipped"]:
                return "Holds the heartroot: the shell is open. Strike!"
            case "mine" if self.doing != "near":
                return DIGS.get(chr(self.map[cell(*args["at"])]), "Digs its way")
        if self.doing == "guard":
            return "Protects you"
        if self.doing == "night":
            return self.shelter.tell() or "Opens the shelter"
        if self.count("heartseed"):
            if self.arrived:
                return "Waits at the sapling, so that you can see the tree bloom"
            return "Carries the heartseed home to the sapling. Come along!"
        if self.question:
            return f"Waits for you. {self.question}"
        if self.doing == "stay":
            return "Waits here, as you said"
        if self.doing == "near":
            return "Stays with you" if near else "Comes to you"
        if self.doing == "boss":
            if not self.holds:
                held = self.person["act"] == "hold"
                return "Strikes: keep holding!" if held else "Lures the worm. Hold the root when it calls"
            return "Rests its hands" if self.o["slipped"] else "Will hold the root when you are at the worm"
        if self.person["pos"][1] < SEAL and not self.armed():
            return "Cannot follow you yet: it needs iron armour first"
        if self.o["galls_left"] == 1 and self.doing == "descend":
            return "Waits at the heartroot. Cut the last gall when you are both well"
        return (
            GOALS.get(self.goal_name, PLANS.get(self.doing, "Looks around"))
            if self.path
            else PLANS.get(self.doing, "Looks around")
        )
