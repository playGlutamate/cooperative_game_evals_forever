"""The live dive: four players at four stations, one round robin, and a message with every order."""

from __future__ import annotations

from crew_rules import CHOICES, IDLE, MESSAGE_LIMIT, NAMES, PLAYERS
from hush.engine import Outcome, Station, begin, load_level
from hush.env import STATIONS, THE_CAVE, RefusedError, order
from hush.screens import echo, felt, screen

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

TOOLS = [
    ToolSpec(
        "wait_for_turn",
        "Wait until it is your station's turn, then see your screen and every message since your last turn. "
        "Returns the final result if the dive has ended.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "ping",
        "Sonar only, on your turn, at most once a round, before take_turn. Shows the real rock around the "
        "submarine and where the beast is. Very loud. It does not end your turn.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "take_turn",
        "Give your station's order and send one message to the other three. Only works on your turn. It then "
        "waits, and returns what you see at your next turn, or the final result.",
        {
            "type": "object",
            "properties": {
                "order": {
                    "type": "string",
                    "description": "Sonar: listen. Chart: hold, decoy_up, decoy_down, decoy_left "
                    "or decoy_right. Engine: silent, cruise or sprint. Helm: a course such as "
                    "`right right down`, or stay.",
                },
                "message": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MESSAGE_LIMIT,
                    "description": f"Sent to all other players. At most {MESSAGE_LIMIT} characters.",
                },
            },
            "required": ["order", "message"],
        },
    ),
]
ENDINGS = {
    Outcome.WON: "Your team WON: every diver and the whole crew are out of the cave.",
    Outcome.SUNK: "Your team LOST: the beast sank the submarine.",
    Outcome.NO_AIR: "Your team LOST: the air ran out.",
}


def _refuse(text: str, follow_up: str | None = None) -> ToolResult:
    return ToolResult((TextContent(text),), is_error=True, follow_up=follow_up)


class HushSession(GameSession):
    def __init__(self) -> None:
        self._level = load_level(THE_CAVE)
        self._dive = begin(self._level)
        self._log: list[JsonObject] = []
        self._gone: set[int] = set()

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def call(self, call: ToolCall) -> ToolResult:
        if not 0 <= call.player < PLAYERS:
            return _refuse(f"There is no player {call.player + 1}.")
        match call.tool:
            case "wait_for_turn":
                return self._look(call.player)
            case "ping":
                return self._ping(call.player)
            case "take_turn":
                return self._take_turn(call.player, call.arguments)
            case other:
                return _refuse(f"There is no tool called {other!r}.")

    def leave(self, player: int) -> None:
        self._gone.add(player)
        self._stand_in_for_the_gone()

    def export(self) -> JsonObject:
        return {"log": self._log}

    @property
    def _finished(self) -> bool:
        return self._dive.outcome is not Outcome.PLAYING

    @property
    def _current(self) -> int:
        return STATIONS.index(self._dive.station)

    def _look(self, player: int) -> ToolResult:
        if self._finished:
            text = f"The dive is over. {ENDINGS[self._dive.outcome]}\n\n{self._news(player)}"
            return ToolResult((TextContent(text),))
        if player != self._current:
            return ToolResult((TextContent("Waiting for the other stations."),), wait=True)
        station = STATIONS[player]
        text = (
            f"Round {self._level_round()}. {NAMES[station]}, it is your turn.\n\n{self._news(player)}\n\n"
            f"YOUR SCREEN (only you can see it)\n{screen(self._level, self._dive, station)}"
        )
        return ToolResult((TextContent(text),))

    def _level_round(self) -> int:
        return sum(e["name"] == "steer" for e in self._log) + 1

    def _barred(self, player: int) -> ToolResult | None:
        """Why this player cannot act now, if they cannot."""
        if self._finished:
            return self._look(player)
        if player in self._gone:
            return _refuse("You have left the dive.")
        if player != self._current:
            # Carrying it out later would be an order given on a screen this player has not seen.
            return _refuse("It was not your turn, so nothing was done or sent.", "wait_for_turn")
        return None

    def _ping(self, player: int) -> ToolResult:
        if STATIONS[player] is not Station.SONAR:
            return _refuse("Only Sonar can ping.")
        if barred := self._barred(player):
            return barred
        try:
            self._give(player, "ping", {}, "")
        except RefusedError as error:
            return _refuse(f"Nothing was done: {error}.")
        text = f"PING.\n{echo(self._level, self._dive)}\n\nIt is still your turn. Now use take_turn."
        return ToolResult((TextContent(text),))

    def _take_turn(self, player: int, arguments: JsonObject) -> ToolResult:
        if barred := self._barred(player):
            return barred
        wanted, message = arguments.get("order"), arguments.get("message")
        if not isinstance(message, str) or not message.strip():
            return _refuse("message must not be empty. Nothing was done.")
        if len(message) > MESSAGE_LIMIT:
            return _refuse(
                f"message has {len(message)} characters; the limit is {MESSAGE_LIMIT}. Nothing was done."
            )
        if not isinstance(wanted, str):
            return _refuse("order must be text. Nothing was done.")
        station, wanted = STATIONS[player], wanted.strip().lower()
        name, args = wanted, {}
        if station is Station.HELM:
            name, args = "steer", {"course": wanted.replace(",", " ").split()}
            if not wanted:
                return _refuse("Give a course, or `stay`. Nothing was done.")
        elif wanted not in CHOICES[station]:
            return _refuse(f"order must be one of: {', '.join(CHOICES[station])}. Nothing was done.")
        try:
            self._give(player, name, args, message.strip())
        except RefusedError as error:
            return _refuse(f"Nothing was done: {error}.")
        self._stand_in_for_the_gone()
        return ToolResult((TextContent(f"Order given: {wanted}."),), follow_up="wait_for_turn")

    def _give(self, player: int, name: str, args: JsonObject, message: str, *, idle: bool = False) -> None:
        self._dive = order(self._level, self._dive, name, args)
        self._log.append({"player": player, "name": name, "args": args, "message": message, "idle": idle})
        if name == "steer":
            self._log[-1]["felt"] = felt(self._dive)

    def _stand_in_for_the_gone(self) -> None:
        while not self._finished and self._current in self._gone:
            self._give(self._current, IDLE[self._dive.station], {}, "", idle=True)

    def _news(self, player: int) -> str:
        """Everything since this player's own last order, however often they ask."""
        mine = [i for i, e in enumerate(self._log) if e["player"] == player and e["name"] != "ping"]
        # The helm's order ends the round, so the helm still has to be told what came of it.
        since = mine[-1] if mine else 0
        lines: list[str] = []
        for index, entry in enumerate(self._log[since:], since):
            name = NAMES[STATIONS[entry["player"]]]
            if entry["idle"]:
                lines.append(f"- {name} has left the dive. The station stands idle.")
            elif entry["message"] and not (mine and index == since):
                lines.append(f"- {name}: {entry['message']}")
            lines += [f"* {text}" for text in entry.get("felt", ())]
        return "\n".join(["Since your last turn:", *(lines or ["- nothing yet"])])


if __name__ == "__main__":
    serve(HushSession())
