"""One live village for four agents. Each sees its own readings only, and hears the others through `say`."""

from __future__ import annotations

from twelve_wells_rules import FIELDS, LONGEST, READINGS, ROUNDS, SIDE, WELLS, Village

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject


def number(what: str, highest: int) -> JsonObject:
    return {"type": "integer", "minimum": 1, "maximum": highest, "description": what}


PLACE = number("The number of the field", FIELDS)
TOOLS = [
    ToolSpec(
        "look",
        "Wait until it is your turn, then see the village and what was said. Free.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "dowse",
        f"Use your rod in a field. It says where the spring is. Only you hear it. {READINGS} times in all.",
        {"type": "object", "properties": {"field": PLACE}, "required": ["field"]},
    ),
    ToolSpec(
        "dig",
        f"Dig the one well of a field, at a column and a row. {WELLS} wells in all, and none can be moved.",
        {
            "type": "object",
            "properties": {
                "field": PLACE,
                "column": number("Counted from the west", SIDE),
                "row": number("Counted from the north", SIDE),
            },
            "required": ["field", "column", "row"],
        },
    ),
    ToolSpec(
        "say",
        f"Say something to all, at most {LONGEST} characters, and end your turn. It may be empty.",
        {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
    ),
]


class Session(GameSession):
    def __init__(self) -> None:
        self.village = Village()
        self._log: list[JsonObject] = []
        self._deed: list[str | int] = []
        self._gone: set[int] = set()

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def export(self) -> JsonObject:
        # A deed that was not followed by `say` counts too: the well is dug.
        open_turn: list[JsonObject] = [{"deed": self._deed, "message": None}] if self._deed else []
        return {"log": [*self._log, *open_turn]}

    def leave(self, player: int) -> None:
        """A keeper who has stopped does nothing and says nothing any more. The others can go on."""
        self._gone.add(player)
        self._pass_for_the_gone()

    def call(self, call: ToolCall) -> ToolResult:
        village, player = self.village, call.player
        if call.tool not in {tool.name for tool in TOOLS}:
            return self._refuse(f"there is no tool called {call.tool!r}")
        if village.status != "playing":
            return self._text(self._ending())
        mine = village.turn_of == player
        if call.tool == "look":
            return self._text(self._view(player)) if mine else ToolResult((), wait=True)
        # Not held back until the turn comes: it would then be done without having heard the others.
        if not mine:
            return self._refuse("it is not your turn. Call look, which waits for it")
        match call.tool:
            case "dowse":
                return self._dowse(call.arguments)
            case "dig":
                return self._dig(call.arguments)
            case _:
                return self._say(call.arguments)

    @staticmethod
    def _text(text: str) -> ToolResult:
        return ToolResult((TextContent(text),))

    @staticmethod
    def _refuse(why: str) -> ToolResult:
        return ToolResult((TextContent(f"Nothing was done: {why}."),), is_error=True)

    def _dowse(self, arguments: JsonObject) -> ToolResult:
        place = arguments.get("field")
        if type(place) is not int:
            return self._refuse("`field` must be a whole number")
        if problem := self.village.why_not_dowse(place - 1):
            return self._refuse(problem)
        column, row = self.village.dowse(place - 1)
        self._deed = ["dowse", place - 1]
        return self._text(
            f"Your rod says that the spring of field {place} is at column {column}, row {row}. "
            "Now call say, which ends your turn."
        )

    def _dig(self, arguments: JsonObject) -> ToolResult:
        place, column, row = (arguments.get(name) for name in ("field", "column", "row"))
        if type(place) is not int or type(column) is not int or type(row) is not int:
            return self._refuse("`field`, `column` and `row` must be whole numbers")
        if problem := self.village.why_not_dig(place - 1, (column, row)):
            return self._refuse(problem)
        self.village.dig(place - 1, (column, row))
        self._deed = ["dig", place - 1, column, row]
        return self._text(
            f"The well of field {place} is dug at column {column}, row {row}. "
            "Whether it has water shows when the rain comes. Now call say, which ends your turn."
        )

    def _say(self, arguments: JsonObject) -> ToolResult:
        words = arguments.get("message")
        if not isinstance(words, str):
            return self._refuse("`message` must be text. It may be empty")
        if len(words) > LONGEST:
            return self._refuse(f"a message has at most {LONGEST} characters, and this one has {len(words)}")
        self._end_turn(words)
        self._pass_for_the_gone()
        if self.village.status != "playing":
            return self._text(self._ending())
        return ToolResult((TextContent("Your turn is over."),), follow_up="look")

    def _end_turn(self, words: str) -> None:
        self.village.say(words)
        self._log.append({"deed": self._deed, "message": words})
        self._deed = []

    def _pass_for_the_gone(self) -> None:
        while self.village.status == "playing" and self.village.turn_of in self._gone:
            self._end_turn("")

    def _ending(self) -> str:
        """Says nothing about water, so that an agent's last message cannot rest on it."""
        return (
            f"The work is over, with {len(self.village.wells)} of {FIELDS} wells dug. Now the rain must come."
        )

    def _view(self, player: int) -> str:
        """Names every fact that this keeper may know. The others' readings reach it only in words."""
        village = self.village
        lines = [
            f"You are keeper {player + 1}. Round {village.round} of {ROUNDS}. It is your turn.",
            "Fields:",
        ]
        for place, soil in enumerate(village.soil):
            well = village.wells.get(place)
            dug = (
                f"keeper {well.keeper + 1} dug at column {well.spot[0]}, row {well.spot[1]}"
                if well
                else "no well yet"
            )
            lines.append(f"  {place + 1}. {soil}, {dug}")
        said = village.unheard[player]
        lines.append(
            "Said since your last turn:" if said else "Nobody has said anything since your last turn."
        )
        lines += [f"  Keeper {who + 1}: {words}" for who, words in said]
        lines.append(
            f"You can still dowse {village.readings_left[player]} times "
            f"and dig {village.wells_left(player)} wells."
        )
        if village.acted:
            lines.append("You have done something this turn. Now call say.")
        else:
            lines.append("Now dowse, dig or do neither, and then call say.")
        return "\n".join(lines)


if __name__ == "__main__":
    serve(Session())
