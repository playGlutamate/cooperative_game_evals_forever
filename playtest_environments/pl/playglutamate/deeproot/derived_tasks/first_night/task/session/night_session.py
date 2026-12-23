"""The live game. Each tool plays one or more of the engine's own steps, and the log keeps every one of them.

The tools use only what `Game.observe()` tells a player. They save typing, and take no decision.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable

from deeproot.blocks import BLOCKS, FOOD, PLACEABLE, RECIPES
from deeproot.engine import DIRECTIONS, Game
from night_rules import DAWN, GOALS, SEED

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

type Spot = tuple[int, int, int]

DUSK = 360
LONGEST_WAIT = 100
NEAR = "at most 4 blocks to the side, and at most 3 above or 2 below your feet"
LONGEST_WALK = 40
HOSTILE = ("husk", "rootling")
SOLID = {b.letter: b.solid for b in BLOCKS}
NAMES = {b.letter: b.name for b in BLOCKS}
# What `look` lists, with the letter of each block.
WANTED = {
    "log": "LP",
    "stone": "s",
    "coal_ore": "c",
    "berry_bush": "b",
    "water": "~",
    "workbench": "W",
    "furnace": "F",
}
SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
WHOLE: JsonObject = {"type": "integer"}


def spec(
    name: str, text: str, properties: JsonObject | None = None, required: tuple[str, ...] = ()
) -> ToolSpec:
    return ToolSpec(
        name, text, {"type": "object", "properties": properties or {}, "required": list(required)}
    )


AT = {"x": WHOLE, "y": WHOLE, "z": WHOLE}
TOOLS = [
    spec("look", "See yourself, the time, what is near and a small map. Free: no time passes."),
    spec(
        "walk",
        "Walk to a column x, z that you can see. Stops early if you are hurt or a husk comes close.",
        {"x": WHOLE, "z": WHOLE},
        ("x", "z"),
    ),
    spec("mine", "Mine the block at x, y, z until it breaks. It must be within 4 blocks.", AT, tuple(AT)),
    spec(
        "place",
        "Place a block at x, y, z, against a solid one. At your own feet, it lifts you by one.",
        {"block": {"type": "string", "enum": list(PLACEABLE)}, **AT},
        ("block", *AT),
    ),
    spec("craft", "Craft an item once.", {"item": {"type": "string", "enum": list(RECIPES)}}, ("item",)),
    spec("attack", "Strike the nearest creature in reach. You can strike once in 3 steps."),
    spec("eat", "Eat something.", {"item": {"type": "string", "enum": list(FOOD)}}, ("item",)),
    spec(
        "wait",
        f"Let 1 to {LONGEST_WAIT} steps pass. Stops early if you are hurt.",
        {"steps": {"type": "integer", "minimum": 1, "maximum": LONGEST_WAIT}},
        ("steps",),
    ),
]


class View:
    """The blocks around the player, as `observe()` gives them."""

    def __init__(self, game: Game) -> None:
        self.seen = game.observe()
        blocks = self.seen["blocks"]
        self._origin, self._size, self._cells = blocks["origin"], blocks["size"], blocks["cells"]
        x, y, z = self.seen["pos"]
        self.me: Spot = (x, y, z)

    def letter(self, spot: Spot) -> str:
        """An empty text for a place that is out of sight."""
        x, y, z = (spot[i] - self._origin[i] for i in range(3))
        wide, high, deep = self._size
        if not (0 <= x < wide and 0 <= y < high and 0 <= z < deep):
            return ""
        return str(self._cells[x + wide * (z + deep * y)])

    def open(self, spot: Spot) -> bool:
        letter = self.letter(spot)
        return bool(letter) and not SOLID[letter]

    def free(self, spot: Spot) -> bool:
        """Room for a body, feet here."""
        x, y, z = spot
        return self.open(spot) and self.open((x, y + 1, z)) and self.letter(spot) not in ("~", "e")

    def after(self, spot: Spot, way: str) -> Spot | None:
        """Where one step leads: up one block at most, or down three."""
        dx, dz, _ = DIRECTIONS[way]
        x, y, z = spot[0] + dx, spot[1], spot[2] + dz
        if not self.open((x, y, z)):
            y += 1
            if not self.open((spot[0], spot[1] + 2, spot[2])):
                return None
        if not self.free((x, y, z)):
            return None
        for lower in range(y, y - 4, -1):
            if self.letter((x, lower - 1, z)) == "~" or not self.letter((x, lower - 1, z)):
                return None
            if not self.open((x, lower - 1, z)):
                return (x, lower, z)
        return None

    def way_to(self, x: int, z: int) -> tuple[list[str], bool]:
        """The steps to the column, or to the reachable place nearest to it, and whether it gets there."""
        came: dict[Spot, tuple[Spot, str] | None] = {self.me: None}
        queue = deque([self.me])
        best = self.me

        def far(spot: Spot) -> int:
            return abs(spot[0] - x) + abs(spot[2] - z)

        while queue:
            here = queue.popleft()
            if far(here) < far(best):
                best = here
            if far(best) == 0:
                break
            for way in DIRECTIONS:
                following = self.after(here, way)
                if following is not None and following not in came:
                    came[following] = (here, way)
                    queue.append(following)
        steps: list[str] = []
        spot = best
        while (before := came[spot]) is not None:
            spot, way = before
            steps.append(way)
        return steps[::-1], far(best) == 0

    def nearest(self, letters: str) -> tuple[Spot, bool] | None:
        """The nearest such block, one with an open side first, and whether it has one."""
        wide, _, deep = self._size
        found: list[tuple[bool, int, Spot]] = []
        for n, letter in enumerate(self._cells):
            if letter in letters:
                x, z, y = n % wide, n // wide % deep, n // (wide * deep)
                spot = (x + self._origin[0], y + self._origin[1], z + self._origin[2])
                bare = any(self.open((spot[0] + a, spot[1] + b, spot[2] + c)) for a, b, c in SIDES)
                found.append((not bare, sum(abs(spot[i] - self.me[i]) for i in range(3)), spot))
        if not found:
            return None
        buried, _, spot = min(found)
        return spot, not buried

    def hostile(self) -> list[JsonObject]:
        return [m for m in self.seen["mobs"] if m["kind"] in HOSTILE]

    def distance(self, mob: JsonObject) -> int:
        return sum(abs(int(mob["pos"][i]) - self.me[i]) for i in range(3))

    def map(self) -> list[str]:
        """Seen from above, north at the top. Each tile compares the ground there with the player's feet."""
        x0, y0, z0 = self.me
        rows: list[str] = []
        for z in range(z0 - 8, z0 + 9):
            row = ""
            for x in range(x0 - 8, x0 + 9):
                row += "@" if (x, z) == (x0, z0) else self._tile(x, y0, z)
            rows.append(f"  z={z:<3}{row}")
        return [f"  x runs from {x0 - 8} on the left to {x0 + 8} on the right", *rows]

    def _tile(self, x: int, feet: int, z: int) -> str:
        column = [self.letter((x, y, z)) for y in range(feet + 6, feet - 7, -1)]
        if not any(column):
            return " "
        for y, letter in zip(range(feet + 6, feet - 7, -1), column, strict=True):
            if letter in ("L", "P"):
                return "t"
            if letter in ("W", "F", "T"):
                return letter
            if letter == "~":
                return "~"
            if letter and letter not in "lp" and SOLID[letter]:
                step = y + 1 - feet
                return (
                    "."
                    if step == 0
                    else "+"
                    if step == 1
                    else "#"
                    if step > 1
                    else "-"
                    if step >= -3
                    else "v"
                )
        return "v"


class NightSession(GameSession):
    def __init__(self) -> None:
        self.game = Game(SEED)
        self._log: list[list[object]] = []
        self._happened: list[str] = []

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def export(self) -> JsonObject:
        return {"steps": self._log}

    @property
    def over(self) -> bool:
        return self.game.status != "playing" or self.game.step_count >= DAWN

    def call(self, call: ToolCall) -> ToolResult:
        known = next((t for t in TOOLS if t.name == call.tool), None)
        if known is None:
            return self._text(f"There is no tool called {call.tool!r}.", is_error=True)
        if problem := self._problem(known, call.arguments):
            return self._text(f"No time passed: {problem}.", is_error=True)
        if call.tool == "look":
            return self._text(self._describe())
        if self.over:
            return self._text(self._ending())
        self._happened = []
        does: dict[str, Callable[[JsonObject], str]] = {
            "walk": self._walk, "mine": self._mine, "place": self._place, "craft": self._craft,
            "attack": lambda _: self._once("attack", {}, "You strike."), "eat": self._eat, "wait": self._wait,
        }  # fmt: skip
        said = does[call.tool](call.arguments)
        parts = [said, *self._happened, self._ending() if self.over else self._status()]
        return self._text("\n".join(part for part in parts if part))

    @staticmethod
    def _text(text: str, *, is_error: bool = False) -> ToolResult:
        return ToolResult((TextContent(text),), is_error=is_error)

    @staticmethod
    def _problem(tool: ToolSpec, arguments: JsonObject) -> str:
        """The engine refuses some arguments with an exception. Here they come back as words."""
        for name in tool.input_schema["required"]:
            wanted, value = tool.input_schema["properties"][name], arguments.get(name)
            if wanted["type"] == "integer" and type(value) is not int:
                return f"`{name}` must be a whole number"
            if "enum" in wanted and value not in wanted["enum"]:
                return f"`{name}` must be one of {', '.join(wanted['enum'])}"
            if "minimum" in wanted and not wanted["minimum"] <= value <= wanted["maximum"]:
                return f"`{name}` must be from {wanted['minimum']} to {wanted['maximum']}"
        return ""

    # --- playing ---

    def _step(self, name: str, args: JsonObject) -> bool:
        """One step of the engine. Returns whether to go on: not after a wound, and not after the end."""
        before = len(self.game.latched)
        self.game.step(name, args)
        self._log.append([name, args])
        hurt = False
        for event in self.game.events:
            match event["kind"]:
                case "hurt":
                    hurt = True
                    self._happened.append(f"You lost {event['amount']} health: {event['by']}.")
                case "dusk":
                    self._happened.append("Night falls. Husks rise in the dark.")
        self._happened += [f"GOAL REACHED: {goal}." for goal in self.game.latched[before:] if goal in GOALS]
        return not hurt and not self.over

    def _once(self, name: str, args: JsonObject, done: str) -> str:
        self._step(name, args)
        why = self.game.message.replace("within 4 blocks", NEAR)
        why = why.replace("nothing to fix it to", "there is no solid block on any side of that place")
        return f"That did not work: {why}." if why else done

    def _walk(self, args: JsonObject) -> str:
        close = {m["id"] for m in View(self.game).hostile()}
        for _ in range(LONGEST_WALK):
            view = View(self.game)
            steps, arrives = view.way_to(args["x"], args["z"])
            if not steps:
                x, y, z = view.me
                if arrives:
                    return f"You are at {x}, {y}, {z}."
                return f"You are at {x}, {y}, {z}. There is no way from here that gets closer."
            before = view.me
            going = self._step("move", {"dir": steps[0]})
            # Falling takes steps of its own.
            while going and not self._landed():
                going = self._step("wait", {})
            if not going:
                return "You stopped."
            view = View(self.game)
            if view.me == before:
                return f"You stopped: {self.game.message or 'something is in the way'}."
            if any(m["id"] not in close and view.distance(m) <= 6 for m in view.hostile()):
                return "You stopped: a husk is close."
        return "You walked a long way and stopped to look around."

    def _landed(self) -> bool:
        view = View(self.game)
        x, y, z = view.me
        return not view.open((x, y - 1, z)) or view.letter(view.me) == "~"

    def _mine(self, args: JsonObject) -> str:
        at = (args["x"], args["y"], args["z"])
        name = NAMES.get(View(self.game).letter(at), "nothing")
        had = dict(self.game.players[0].inventory)
        for _ in range(60):
            going = self._step("mine", {"at": list(at)})
            if self.game.message:
                return f"That did not work: {self.game.message}."
            if any(event["kind"] == "break" for event in self.game.events):
                got = [
                    f"{count - had.get(item, 0)} {item}"
                    for item, count in self.game.players[0].inventory.items()
                    if count > had.get(item, 0)
                ]
                while going and not self._landed():
                    going = self._step("wait", {})
                return f"The {name} breaks." + (
                    f" You get {', '.join(got)}." if got else " It gives nothing."
                )
            if not going:
                return "You stopped before it broke."
        return "It does not break."

    def _place(self, args: JsonObject) -> str:
        at = [args["x"], args["y"], args["z"]]
        return self._once("place", {"block": args["block"], "at": at}, f"You place {args['block']}.")

    def _craft(self, args: JsonObject) -> str:
        made = RECIPES[args["item"]].makes
        return self._once("craft", {"item": args["item"]}, f"You make {made} {args['item']}.")

    def _eat(self, args: JsonObject) -> str:
        return self._once("eat", {"item": args["item"]}, f"You eat {args['item']}.")

    def _wait(self, args: JsonObject) -> str:
        for count in range(1, args["steps"] + 1):
            if not self._step("wait", {}):
                return f"You waited {count} steps."
        return f"You waited {args['steps']} steps."

    # --- telling ---

    def _status(self) -> str:
        p, now = self.game.players[0], self.game.step_count
        when = f"night falls in {DUSK - now}" if now < DUSK else f"night, dawn in {DAWN - now}"
        have = ", ".join(f"{count} {item}" for item, count in sorted(p.inventory.items())) or "nothing"
        body = f"health {p.health}/20, food {p.food}/20 | at {p.x}, {p.y}, {p.z}"
        return f"[step {now}, {when} | {body} | you have {have}]"

    def _ending(self) -> str:
        reached = [g for g in GOALS if g in self.game.latched]
        end = "You died" if self.game.status != "playing" else "The sun rises and you are alive"
        count = f"{len(reached)} of {len(GOALS)} goals"
        return f"{end}. The task is over, with {count}: {', '.join(reached) or 'none'}."

    def _describe(self) -> str:
        view = View(self.game)
        goals = ", ".join(f"{g} {'done' if g in self.game.latched else 'open'}" for g in GOALS)
        lines = [self._ending() if self.over else self._status(), f"Goals: {goals}", "", "Nearest blocks:"]
        for name, letters in WANTED.items():
            if (found := view.nearest(letters)) is not None:
                (x, y, z), bare = found
                away = sum(abs(a - b) for a, b in zip((x, y, z), view.me, strict=True))
                lines.append(f"  {name} at {x}, {y}, {z}, {away} away" + ("" if bare else ", buried"))
        lines.append("Creatures:")
        mobs = sorted(view.seen["mobs"], key=view.distance)[:6]
        for mob in mobs:
            x, y, z = mob["pos"]
            lines.append(
                f"  {mob['kind']} at {x}, {y}, {z}, {view.distance(mob)} away, health {mob['health']}"
            )
        if not mobs:
            lines.append("  none")
        lines += ["Map, seen from above, north at the top:", *view.map()]
        lines += [
            "  @ you   . level ground   + one step up   # a wall   - lower, safe to drop   v a deep drop",
            "  t tree   ~ water   T the sapling   W workbench   F furnace",
        ]
        return "\n".join(lines)


if __name__ == "__main__":
    serve(NightSession())
