"""The live game. The agent sees `describe()` and nothing else: the state holds the order of the cards."""

from __future__ import annotations

from through_the_wood_rules import MAX_PICKS, new_game
from wickerwood.env import PICK

from core.session import GameSession, serve
from interfaces import Action, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

NUMBER: JsonObject = {"type": "integer", "minimum": 1}


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


class Session(GameSession):
    def __init__(self) -> None:
        self._game = new_game()
        self._log: list[int] = []

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                "look", "Show where you are and what you can pick.", {"type": "object", "properties": {}}
            ),
            ToolSpec(
                "pick",
                "Pick one option by its number in the list, then see what happened and the new list.",
                {"type": "object", "properties": {"number": NUMBER}, "required": ["number"]},
            ),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "look":
                return text(self._game.describe())
            case "pick":
                return self._pick(call.arguments.get("number"))
            case other:
                return text(f"There is no tool called {other!r}.", is_error=True)

    def export(self) -> JsonObject:
        return {"picks": self._log}

    def _pick(self, number: object) -> ToolResult:
        if self._game.status() is not Status.PLAYING or len(self._log) >= MAX_PICKS:
            return text(f"The run is over.\n{self._game.describe()}")
        result = self._game.step(Action(PICK, args={"number": number}))
        if not result.changed:
            return text(f"{result.message} Nothing happened.", is_error=True)
        assert isinstance(number, int)
        self._log.append(number)
        return text(self._game.describe())


if __name__ == "__main__":
    serve(Session())
