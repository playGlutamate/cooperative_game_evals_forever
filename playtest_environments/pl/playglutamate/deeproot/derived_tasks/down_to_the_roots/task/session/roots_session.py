"""The live game. A tool plays many of the engine's own steps, and the log keeps every one of them.

The tools use only what `Game.observe()` tells a player, now or earlier. They find the way and swing the pick.
What to do, when to turn back and how to fight are left to the agent.
"""

from __future__ import annotations

from collections.abc import Callable

from deeproot.blocks import BLOCKS, FOOD, RECIPES
from deeproot.engine import Game
from roots_rules import GOALS, SEED, play_first_day
from walker import (
    DIRECTION,
    HOSTILE,
    NEVER,
    OPEN,
    SIDES,
    WATER,
    WORM,
    Act,
    Cell,
    Walker,
    X,
    Y,
    Z,
    cell,
    climb,
    far,
    place,
)

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

LONGEST = 400  # steps of the engine in one call
WOUND = 5  # a call ends early once this much health is lost
FAR = 16
WAYS = {name: side for side, name in DIRECTION.items()}
NAMES = {b.letter: b.name for b in BLOCKS}
# What can be collected: the letters of its blocks, and what ends up in the bag.
COLLECT: dict[str, tuple[str, str]] = {
    "log": ("LP", "log"),
    "dirt": ("dgmnx", "dirt"),
    "stone": ("sr", "stone"),
    "coal": ("c", "coal"),
    "iron_ore": ("i", "iron_ore"),
    "berry": ("b", "berry"),
    "glowcap": ("o", "glowcap"),
    "gall": ("G", ""),
}
# What `look` lists.
SIGHTS = {
    "log": "LP", "coal_ore": "c", "iron_ore": "i", "berry_bush": "b", "workbench": "W", "furnace": "F",
    "water": "~", "glowcap": "o", "ember": "e", "gall": "G", "heartroot": "H",
}  # fmt: skip
STATIONS = {"workbench": "W", "furnace": "F"}
STANCES = {
    "keep_away": "step away from it",
    "sidestep": "step two blocks out of its line and stay there",
    "close_in": "go to it and strike",
}
WHOLE: JsonObject = {"type": "integer"}


def choice(values: object) -> JsonObject:
    return {"type": "string", "enum": list(values)}  # type: ignore[call-overload]


def count(most: int) -> JsonObject:
    return {"type": "integer", "minimum": 1, "maximum": most}


def spec(name: str, text: str, properties: JsonObject | None = None) -> ToolSpec:
    wanted = properties or {}
    return ToolSpec(name, text, {"type": "object", "properties": wanted, "required": list(wanted)})


TOOLS = [
    spec(
        "look",
        "See yourself, your goals, the useful places you know of, and creatures. Free: no time passes.",
    ),
    spec(
        "go_to",
        "Go to a place, or right beside it. Digs, climbs and builds where there is no path.",
        {"x": WHOLE, "y": WHOLE, "z": WHOLE},
    ),
    spec(
        "explore",
        "Go up to 16 blocks in one direction and end at the given height y, digging where needed.",
        {"direction": choice(WAYS), "y": count(40)},
    ),
    spec(
        "collect",
        "Go to the nearest such things you know of and take them, until you have so many more.",
        {"what": choice(COLLECT), "count": count(40)},
    ),
    spec("hunt", "Chase and kill the nearest puffling you can see, for 2 meat."),
    spec("craft", "Make an item, several times if you like.", {"item": choice(RECIPES), "times": count(40)}),
    spec(
        "set_up",
        "Put down a workbench, furnace or torch that you carry.",
        {"what": choice([*STATIONS, "torch"])},
    ),
    spec("pack_up", "Take back a workbench and a furnace that stand near you."),
    spec("eat", "Eat.", {"item": choice(FOOD), "times": count(10)}),
    spec(
        "rest",
        "Wall yourself in with dirt or stone and wait. Stops when the steps are over, or if you are hurt.",
        {"steps": count(400)},
    ),
    spec(
        "fight",
        "Face the nearest enemy: "
        + "; ".join(f"`{name}` to {what}" for name, what in STANCES.items())
        + ". Ends when it dies, when the worm changes what it does, when you are "
        "badly hurt, or after 30 steps.",
        {"stance": choice(STANCES)},
    ),
    spec("plant", "Give the heartseed to the sapling. You must stand within 4 blocks of it."),
]


class RootsSession(GameSession):
    def __init__(self) -> None:
        self.game = Game(SEED)
        self.walker = Walker()
        self.walker.look(self.game.observe())
        play_first_day(self.game)
        self.walker.look(self.game.observe())
        self._log: list[list[object]] = []
        self._happened: list[str] = []
        self._struck = -10
        self._lost = 0

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def export(self) -> JsonObject:
        return {"steps": self._log}

    @property
    def over(self) -> bool:
        return self.game.status != "playing"

    def call(self, call: ToolCall) -> ToolResult:
        known = next((t for t in TOOLS if t.name == call.tool), None)
        if known is None:
            return self._text(f"There is no tool called {call.tool!r}.", is_error=True)
        if problem := self._problem(known, call.arguments):
            return self._text(f"No time passed: {problem}.", is_error=True)
        if call.tool == "look":
            return self._text(self._describe())
        if self.over:
            return self._text(self._status())
        self._happened, self._lost = [], 0
        before = self._known()
        does: dict[str, Callable[[JsonObject], str]] = {
            "go_to": self._go_to, "explore": self._explore, "collect": self._collect, "hunt": self._hunt,
            "craft": self._craft, "set_up": self._set_up, "pack_up": self._pack_up, "eat": self._eat,
            "rest": self._rest, "fight": self._fight, "plant": self._plant,
        }  # fmt: skip
        said = does[call.tool](call.arguments)
        if call.tool == "fight" and (worm := self._worm()):
            said += f" It has {worm['health']} health left."
        if self._lost:
            self._happened.append(f"You lost {self._lost} health.")
        return self._text("\n".join([said, *self._happened, *self._news(before), self._status()]))

    @staticmethod
    def _text(text: str, *, is_error: bool = False) -> ToolResult:
        return ToolResult((TextContent(text),), is_error=is_error)

    @staticmethod
    def _problem(tool: ToolSpec, arguments: JsonObject) -> str:
        """The engine refuses some arguments with an exception. Here they come back as words."""
        for name, wanted in tool.input_schema["properties"].items():
            value = arguments.get(name)
            if wanted["type"] == "integer" and type(value) is not int:
                return f"`{name}` must be a whole number"
            if "enum" in wanted and value not in wanted["enum"]:
                return f"`{name}` must be one of {', '.join(wanted['enum'])}"
            if "minimum" in wanted and not wanted["minimum"] <= value <= wanted["maximum"]:
                return f"`{name}` must be from {wanted['minimum']} to {wanted['maximum']}"
        return ""

    # --- One step, and many ---

    def _step(self, act: Act) -> None:
        name, args = act["name"], act.get("args", {})
        self.game.step(name, args)
        self._log.append([name, args])
        for event in self.game.events:
            match event["kind"]:
                case "hurt":
                    self._lost += event["amount"]
                case "milestone" if event["name"] in GOALS:
                    self._happened.append(f"GOAL REACHED: {event['name']}.")
                case "dusk" | "dawn":
                    self._happened.append("Night falls." if event["kind"] == "dusk" else "The sun rises.")
                case "gall":
                    self._happened.append(f"You cut a gall. {event['left']} left.")
                case "boss" if event["phase"] == "wake":
                    self._happened.append("Far off, something huge wakes up. THE GNAW IS COMING FOR YOU.")
                case "kill" if event["mob"] in HOSTILE and "by" not in event:
                    self._happened.append(f"A {event['mob']} is dead.")
                case "death":
                    self._happened.append(f"YOU DIED: {event['by']}.")
        self.walker.look(self.game.observe())

    def _enemies(self) -> list[JsonObject]:
        return sorted((m for m in self.walker.o["mobs"] if m["kind"] in HOSTILE), key=self._away)

    def _away(self, mob: JsonObject) -> int:
        return far(cell(*mob["pos"]), self.walker.me)

    def _worm(self) -> JsonObject | None:
        return next((m for m in self.walker.o["mobs"] if m["kind"] == "gnaw"), None)

    def _strike(self, mobs: list[JsonObject]) -> Act | None:
        """A blow at the first of these that is in reach, once in three steps."""
        if self.game.step_count - self._struck < 3:
            return None
        for mob in mobs:
            x, y, z = (a - b for a, b in zip(mob["pos"], self.walker.o["pos"], strict=True))
            tall = 1 if mob["kind"] == "husk" and y < 1 else 0  # aim at the head of somebody tall
            if x * x + z * z + (y + tall - 1) ** 2 <= 7:
                self._struck = self.game.step_count
                return {"name": "attack", "args": {"id": mob["id"]}}
        return None

    def _run(self, following: Callable[[], Act | None], limit: int = LONGEST) -> str:
        """Plays what `following` says until it says None. Returns why it ended early, or an empty text.

        Whoever comes close is struck on the way. The worm ends the call once, when it comes into sight.
        """
        saw_worm = self._worm() is not None
        for _ in range(limit):
            if self._worm() and not saw_worm:
                return "You stopped: the Gnaw is here."
            act = self._strike([m for m in self._enemies() if m["kind"] not in WORM]) or following()
            if act is None:
                return ""
            self._step(act)
            if self.over:
                return "It is over."
            if self._lost >= WOUND:
                return "You stopped: you are being hurt."
            if self.walker.stuck > 40:
                self.walker.path, self.walker.stuck = [], 0
                return "You stopped: you are getting nowhere."
        return "You stopped after a long time."

    # --- The tools ---

    def _go_to(self, args: JsonObject) -> str:
        if not (0 < args["x"] < 63 and 0 < args["y"] < 47 and 0 < args["z"] < 63):
            return "That is outside the world, which runs from 1 to 62 in x and z, and from 1 to 46 in y."
        goal = cell(args["x"], args["y"], args["z"])
        ended = self._run(self._way(f"go {goal}", lambda c: far(c, goal) <= 1, lambda c: climb(c, goal)))
        if ended or far(self.walker.me, goal) <= 1:
            return ended or "You are there."
        return "You found no way that leads there. You got as close as you could."

    def _way(
        self, name: str, goals: Callable[[Cell], bool], guess: Callable[[Cell], int]
    ) -> Callable[[], Act | None]:
        def following() -> Act | None:
            if goals(self.walker.me) and self._landed():
                return None
            return self.walker.go(name, goals, guess) or (None if self._landed() else {"name": "wait"})

        self.walker.failed.pop(name, None)
        return following

    def _landed(self) -> bool:
        me = self.walker.me
        return not self.walker.is_open(me - Y) or self.walker.map[me] == WATER

    def _explore(self, args: JsonObject) -> str:
        side, level, start = WAYS[args["direction"]], args["y"], self.walker.me
        x, z = start & 63, start >> 6 & 63
        x = min(60, max(3, x + 16 * (side == X) - 16 * (side == -X)))
        z = min(60, max(3, z + 16 * (side == Z) - 16 * (side == -Z)))

        def off(c: Cell) -> int:
            up = level - (c >> 12)
            return max(0, abs((c & 63) - x) + abs((c >> 6 & 63) - z) - 2) + (3 * up if up > 0 else -up)

        ended = self._run(self._way(f"explore {x} {level} {z}", lambda c: off(c) <= 1, off))
        moved = abs((self.walker.me & 63) - (start & 63)) + abs(
            (self.walker.me >> 6 & 63) - (start >> 6 & 63)
        )
        return ended or (
            f"You went {moved} blocks {args['direction']}." if moved else "You are at the edge already."
        )

    def _collect(self, args: JsonObject) -> str:
        letters, item = COLLECT[args["what"]]
        if all(self.walker.costs[ord(letter)] >= NEVER for letter in letters):
            return f"Your tools cannot break {args['what']}: you need a better pick."

        def have() -> int:
            return self.walker.count(item) if item else 4 - int(self.walker.o["galls_left"])

        start = have()
        deepest = 15 if args["what"] in {"stone", "dirt", "log"} and self.walker.y > 15 else 1

        def following() -> Act | None:
            if have() - start >= args["count"]:
                return None if self._landed() else {"name": "wait"}
            return self.walker.gather(letters, deepest)

        ended = self._run(following)
        got = have() - start
        less = "" if got >= args["count"] or ended else " You know of no more that you can reach."
        return " ".join(part for part in (ended, f"You got {got} {args['what']}.{less}") if part)

    def _hunt(self, args: JsonObject) -> str:
        meat = self.walker.count("meat")
        herd = [m for m in self.walker.o["mobs"] if m["kind"] == "puffling"]
        if not herd:
            return "You see no puffling."
        prey = min(herd, key=self._away)["id"]

        def following() -> Act | None:
            mob = next((m for m in self.walker.o["mobs"] if m["id"] == prey), None)
            if mob is None or self.walker.count("meat") > meat:
                return None
            if self._away(mob) <= 2:
                return self._strike([mob]) or {"name": "wait"}
            at = cell(*mob["pos"])
            if len(self.walker.path) <= 2:
                self.walker.path = []
            return self.walker.go(f"hunt {at}", lambda c: far(c, at) <= 2, lambda c: max(0, far(c, at) - 2))

        ended = self._run(following, 80)
        return ended or ("You got 2 meat." if self.walker.count("meat") > meat else "It got away.")

    def _craft(self, args: JsonObject) -> str:
        done = 0
        for _ in range(args["times"]):
            self._step({"name": "craft", "args": {"item": args["item"]}})
            if self.game.message or self.over:
                break
            done += 1
        made = f"You made {done * RECIPES[args['item']].makes} {args['item']}." if done else ""
        return " ".join(
            p for p in (made, f"It stopped: {self.game.message}." if self.game.message else "") if p
        )

    def _set_up(self, args: JsonObject) -> str:
        what, w = args["what"], self.walker
        if not w.count(what):
            return f"You carry no {what}."
        for spot in [w.me + s + up for up in (0, Y) for s in SIDES]:
            fixed = any(not w.is_open(spot + s) for s in (*SIDES, -Y))
            if w.is_open(spot) and w.map[spot] != WATER and fixed:
                self._step({"name": "place", "args": {"block": what, "at": place(spot)}})
                if not self.game.message:
                    return f"You put down the {what}."
        for side in SIDES:  # make room in the wall
            if w.costs[w.map[w.me + side]] < NEVER and w.map[w.me + side] not in OPEN:
                ended = self._run(lambda side=side: w.clear(w.me + side), 30)  # type: ignore[misc]
                if ended:
                    return ended
                self._step({"name": "place", "args": {"block": what, "at": place(w.me + side)}})
                if not self.game.message:
                    return f"You made room and put down the {what}."
        return f"There is no room for the {what} here."

    def _pack_up(self, args: JsonObject) -> str:
        taken = []
        for name, letter in STATIONS.items():
            near = [c for c in self.walker.find(letter) if far(c, self.walker.me) <= 9]
            if near:
                had = self.walker.count(name)
                ended = self._run(
                    lambda name=name, letter=letter, had=had: (  # type: ignore[misc]
                        None if self.walker.count(name) > had else self.walker.gather(letter)
                    ),
                    80,
                )
                if ended:
                    return ended
                taken += [name] * (self.walker.count(name) - had)
        return f"You took the {' and the '.join(taken)}." if taken else "Neither stands near you."

    def _eat(self, args: JsonObject) -> str:
        done = 0
        for _ in range(args["times"]):
            self._step({"name": "eat", "args": {"item": args["item"]}})
            if self.game.message or self.over:
                break
            done += 1
        return f"You ate {done} {args['item']}." + (
            f" It stopped: {self.game.message}." if self.game.message else ""
        )

    def _rest(self, args: JsonObject) -> str:
        w, end = self.walker, self.game.step_count + args["steps"]

        def following() -> Act | None:
            if self.game.step_count >= end:
                return None
            taken = {cell(*m["pos"]) for m in self._enemies()}
            for spot in [w.me + s + up for up in (0, Y) for s in SIDES] + [w.me + 2 * Y]:
                if (
                    w.is_open(spot)
                    and spot not in taken
                    and any(not w.is_open(spot + s) for s in (*SIDES, Y, -Y))
                ):
                    act = w.fill(spot)
                    if act and w.map[spot] not in b"to":
                        return act
            return {"name": "wait"}

        return self._run(following) or f"You rested {args['steps']} steps."

    def _plant(self, args: JsonObject) -> str:
        self._step({"name": "plant"})
        if self.game.message:
            return f"That did not work: {self.game.message}."
        while not self.over:
            self._step({"name": "wait"})
        return "The heartseed sinks into the ground. The sapling shoots up into a great tree."

    # --- The fight ---

    def _fight(self, args: JsonObject) -> str:
        enemies = self._enemies()
        if not enemies:
            return "There is no enemy in sight."
        worm = self._worm()
        target = (worm or enemies[0])["id"]
        phase = worm["act"] if worm else ""
        line = self._line(worm or enemies[0])
        sidesteps = 0
        for _ in range(30):
            mob = next((m for m in self.walker.o["mobs"] if m["id"] == target), None)
            if mob is None:
                return "It is dead or gone."
            if worm and mob["act"] != phase and mob["act"] != "hurt":
                was, now = self._saying(phase), self._saying(mob["act"])
                return f"The Gnaw changes: it was {was}, and now it is {now}."
            parts = [mob, *(m for m in self._enemies() if m["id"] != target)]
            act = self._strike(parts) if args["stance"] == "close_in" else None
            if act is None and args["stance"] == "sidestep" and sidesteps < 2:
                act = self._move(lambda c: min(self._along(c, line), 2))
                sidesteps += 1
            elif act is None and args["stance"] == "keep_away":
                spots = [cell(*m["pos"]) for m in parts]
                act = self._move(lambda c, spots=spots: min(far(c, s) for s in spots))  # type: ignore[misc]
            elif act is None and args["stance"] == "close_in":
                at = cell(*mob["pos"])
                if len(self.walker.path) < 2:
                    self.walker.path = []
                act = self.walker.go(
                    f"fight {at}", lambda c, at=at: far(c, at) <= 2, lambda c, at=at: far(c, at)
                )  # type: ignore[misc]
            self._step(act or {"name": "wait"})
            if self.over:
                return "It is over."
            if self._lost >= WOUND:
                return "You are being hurt."
        return "Nothing is decided yet."

    @staticmethod
    def _saying(phase: str) -> str:
        return {"circle": "circling", "charge": "charging", "stunned": "lying stunned"}.get(phase, phase)

    def _line(self, mob: JsonObject) -> tuple[Cell, bool]:
        """Where you stood, and whether the enemy lies more to the east or west than to the north or south."""
        x, _, z = (a - b for a, b in zip(mob["pos"], self.walker.o["pos"], strict=True))
        return self.walker.me, abs(x) >= abs(z)

    @staticmethod
    def _along(c: Cell, line: tuple[Cell, bool]) -> int:
        start, flat = line
        return abs((c >> 6 & 63) - (start >> 6 & 63)) if flat else abs((c & 63) - (start & 63))

    def _move(self, worth: Callable[[Cell], int]) -> Act | None:
        """The step that is worth most, if it is better than standing still."""
        best, chosen = worth(self.walker.me), None
        for side in SIDES:
            to = self.walker.landing(self.walker.me + side)
            if to is not None and worth(to) > best:
                best, chosen = worth(to), side
        return None if chosen is None else {"name": "move", "args": {"dir": DIRECTION[chosen]}}

    # --- Telling ---

    def _known(self) -> dict[str, int]:
        return {name: len(self.walker.find(letters)) for name, letters in SIGHTS.items()}

    def _news(self, before: dict[str, int]) -> list[str]:
        """New finds that matter below ground."""
        found = []
        for name in ("iron_ore", "coal_ore", "gall", "heartroot"):
            more = len(self.walker.find(SIGHTS[name])) - before[name]
            if more > 0:
                found.append(f"{more} {name}")
        return [f"You now know of more: {', '.join(found)}."] if found else []

    def _status(self) -> str:
        p, now = self.game.players[0], self.game.step_count
        reached = [g for g in GOALS if g in self.game.milestones]
        if self.over:
            end = "THE TREE BLOOMS. You have won." if self.game.status == "won" else "You are dead."
            count = f"{len(reached)} of {len(GOALS)} goals"
            return f"{end} The task is over, with {count}: {', '.join(reached) or 'none'}."
        have = ", ".join(f"{n} {item}" for item, n in sorted(p.inventory.items())) or "nothing"
        time = "night" if self.game.is_night else "day"
        return (
            f"[step {now} of 12000, {time} | health {p.health}/20, food {p.food}/20 | "
            f"at {p.x}, {p.y}, {p.z} | "
            f"wearing {', '.join(p.worn) or 'nothing'} | you have {have}]"
        )

    def _describe(self) -> str:
        w = self.walker
        goals = ", ".join(f"{g} {'done' if g in self.game.milestones else 'open'}" for g in GOALS)
        x, y, z = w.o["sapling"]
        lines = [
            self._status(),
            f"Goals: {goals}. Galls left: {w.o['galls_left']}.",
            f"The sapling is at {x}, {y}, {z}.",
        ]
        lines.append("Places you know, nearest first:")
        for name, letters in SIGHTS.items():
            if spots := w.find(letters):
                near = "; ".join(", ".join(map(str, place(c))) for c in spots[:3])
                lines.append(f"  {name}: {len(spots)}, at {near}")
        lines.append("Creatures in sight:")
        shown = [
            m for m in sorted(w.o["mobs"], key=self._away) if m["kind"] not in {"gnaw_segment", "glowmoth"}
        ][:8]
        for mob in shown:
            doing = f", {self._saying(mob['act'])}" if mob["kind"] == "gnaw" else ""
            at = f"{', '.join(map(str, mob['pos']))}, {self._away(mob)} away"
            lines.append(f"  {mob['kind']} at {at}, health {mob['health']}{doing}")
        if not shown:
            lines.append("  none")
        return "\n".join(lines)


if __name__ == "__main__":
    serve(RootsSession())
