"""The live game. The agent sees only what these two tools return."""

from __future__ import annotations

import json

from xxtaskxx_rules import MAX_ACTIONS, new_game

from core.session import GameSession, serve
from interfaces import Action, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


class Session(GameSession):
    def __init__(self) -> None:
        self._game = new_game()
        self._log: list[str] = []

    def tools(self) -> list[ToolSpec]:
        names = list(self._game.action_names())
        actions = {"type": "array", "items": {"type": "string", "enum": names}, "minItems": 1}
        return [
            ToolSpec("look", "Show the state of the game. Free.", {"type": "object", "properties": {}}),
            ToolSpec(
                "act",
                "Play one or more actions in order, then show the state.",
                {"type": "object", "properties": {"actions": actions}, "required": ["actions"]},
            ),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "look":
                return text(self._describe())
            case "act":
                return self._act(call.arguments.get("actions"))
            case other:
                return text(f"There is no tool called {other!r}.", is_error=True)

    def export(self) -> JsonObject:
        return {"actions": self._log}

    def _act(self, actions: object) -> ToolResult:
        names = self._game.action_names()
        if not isinstance(actions, list) or not actions or any(a not in names for a in actions):
            listed = ", ".join(names)
            return text(f"Nothing was played: `actions` must be a list of {listed}.", is_error=True)
        messages: list[str] = []
        for name in actions:
            if self._game.status() is not Status.PLAYING or len(self._log) >= MAX_ACTIONS:
                break
            result = self._game.step(Action(name))
            self._log.append(name)
            if result.message:
                messages.append(result.message)
        return text("\n".join([*messages, self._describe()]))

    def _describe(self) -> str:
        left = MAX_ACTIONS - len(self._log)
        return f"{json.dumps(self._game.state())}\nThe game is {self._game.status()}. Actions left: {left}."


if __name__ == "__main__":
    serve(Session())
