"""The live dive for one captain, who sees all four screens and gives a whole round's orders at once."""

from __future__ import annotations

from hush.engine import AIR, DIRECTIONS, Dive, Gear, Outcome, Station, begin, load_level
from hush.env import STATIONS, THE_CAVE, RefusedError, order
from hush.screens import echo, felt, screen

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

LOG_LIMIT = 400
NO_DECOY = "none"
TOOLS = [
    ToolSpec(
        "look",
        "See all four screens again. Uses no air.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "ping",
        "At most once a round, before give_orders. Shows the real rock around the submarine and where the "
        "beast is. Very loud. It does not end the round.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "give_orders",
        "Give the orders for one round. Then the submarine moves, the beast answers, and you see the screens "
        "for the next round, or the final result. If any order is impossible, none is carried out.",
        {
            "type": "object",
            "properties": {
                "decoy": {"type": "string", "enum": [NO_DECOY, *DIRECTIONS]},
                "gear": {"type": "string", "enum": [g.value for g in Gear]},
                "course": {"type": "string", "description": "Such as `right right down`, or `stay`."},
                "log": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": LOG_LIMIT,
                    "description": "The captain's log: why you do this. People who watch the dive will read "
                    f"it. At most {LOG_LIMIT} characters.",
                },
            },
            "required": ["decoy", "gear", "course", "log"],
        },
    ),
]
ENDINGS = {
    Outcome.WON: "You WON: every diver and the submarine are out of the cave.",
    Outcome.SUNK: "You LOST: the beast sank the submarine.",
    Outcome.NO_AIR: "You LOST: the air ran out.",
}
NAMES = {
    Station.SONAR: "SONAR",
    Station.CHART: "CHART",
    Station.ENGINE: "ENGINE",
    Station.HELM: "HELM",
}


def _say(text: str) -> ToolResult:
    return ToolResult((TextContent(text),))


def _refuse(reason: str) -> ToolResult:
    return ToolResult((TextContent(f"Nothing was done: {reason}."),), is_error=True)


class CaptainSession(GameSession):
    """Its log has the form of the four-player task, so both are graded by the same verifier."""

    def __init__(self) -> None:
        self._level = load_level(THE_CAVE)
        self._dive = begin(self._level)
        self._log: list[JsonObject] = []

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def call(self, call: ToolCall) -> ToolResult:
        if call.player != 0:
            return _refuse("there is only one captain")
        if self._dive.outcome is not Outcome.PLAYING:
            return _say(self._view())
        match call.tool:
            case "look":
                return _say(self._view())
            case "ping":
                return self._ping()
            case "give_orders":
                return self._give_orders(call.arguments)
            case other:
                return _refuse(f"there is no tool called {other!r}")

    def export(self) -> JsonObject:
        return {"log": self._log}

    def _ping(self) -> ToolResult:
        try:
            self._carry_out([("ping", {})], "")
        except RefusedError as error:
            return _refuse(str(error))
        return _say(f"PING.\n{echo(self._level, self._dive)}\n\nThe round goes on. Now use give_orders.")

    def _give_orders(self, arguments: JsonObject) -> ToolResult:
        decoy, gear, course, log = (arguments.get(name) for name in ("decoy", "gear", "course", "log"))
        if decoy != NO_DECOY and (not isinstance(decoy, str) or decoy not in DIRECTIONS):
            return _refuse(f"decoy must be one of {NO_DECOY}, {', '.join(DIRECTIONS)}")
        if not isinstance(gear, str) or gear not in tuple(Gear):
            return _refuse(f"gear must be one of {', '.join(Gear)}")
        steps = course.lower().replace(",", " ").split() if isinstance(course, str) else []
        if not steps:
            return _refuse("give a course, or `stay`")
        if not isinstance(log, str) or not log.strip() or len(log) > LOG_LIMIT:
            return _refuse(f"log must have 1 to {LOG_LIMIT} characters")
        orders: list[tuple[str, JsonObject]] = [
            ("listen", {}),
            ("hold" if decoy == NO_DECOY else f"decoy_{decoy}", {}),
            (gear, {}),
            ("steer", {"course": steps}),
        ]
        try:
            self._carry_out(orders, log.strip())
        except RefusedError as error:
            return _refuse(str(error))
        return _say(self._view())

    def _carry_out(self, orders: list[tuple[str, JsonObject]], log: str) -> None:
        """All of the orders, or none of them. The captain's log goes with the last."""
        dive: Dive = self._dive
        entries: list[JsonObject] = []
        for number, (name, args) in enumerate(orders, 1):
            player = STATIONS.index(dive.station)
            dive = order(self._level, dive, name, args)
            message = log if number == len(orders) else ""
            entries.append({"player": player, "name": name, "args": args, "message": message, "idle": False})
        self._dive = dive
        self._log += entries

    def _view(self) -> str:
        happened = [f"* {text}" for text in felt(self._dive)]
        if self._dive.outcome is not Outcome.PLAYING:
            return "\n".join([*happened, f"The dive is over. {ENDINGS[self._dive.outcome]}"])
        screens = {station: screen(self._level, self._dive, station) for station in STATIONS}
        # Its second line is about the last round's gear, and here the gear is chosen with the course.
        screens[Station.HELM] = screens[Station.HELM].splitlines()[0]
        shown = "\n\n".join(f"{NAMES[station]}\n{text}" for station, text in screens.items())
        return "\n".join([*happened, f"Round {AIR - self._dive.air + 1}.\n\n{shown}"])


if __name__ == "__main__":
    serve(CaptainSession())
