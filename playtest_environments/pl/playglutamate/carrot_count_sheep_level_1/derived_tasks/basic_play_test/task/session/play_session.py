"""The live game. Messages describe what is on screen and never explain how anything behaves."""

from __future__ import annotations

from carrot_count_sheep.env import CarrotCountSheepEnv
from play_limits import ACTION_BUDGET, MAX_ACTIONS_PER_CALL

from core.session import GameSession, serve
from interfaces import Action, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

SYMBOLS = {"#": "W", "~": "~", ".": ".", "P": "P"}
LEGEND = (
    "C = you (a carrot), a number = a sheep with that number on it, "
    'P = a sign reading "put # here", ~ = water, W = brick wall, . = grass'
)
STATUS_TEXT = {
    Status.PLAYING: "The game is still going.",
    Status.WON: "You won!",
    Status.LOST: "You lost.",
}


def draw(view: JsonObject) -> str:
    """One symbol per tile. Sheep and the carrot hide the tile below them, as they do on screen."""
    rows = [[SYMBOLS[cell] for cell in row] for row in view["grid"]]
    for x, y, value in view["sheep"]:
        rows[y][x] = str(value)
    for x, y in view["players"]:
        rows[y][x] = "C"
    return "\n".join(" ".join(row) for row in rows)


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


class PlaySession(GameSession):
    def __init__(self) -> None:
        self._env = CarrotCountSheepEnv()
        self._env.reset()
        self._log: list[str] = []

    def tools(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                "look",
                "Show the board, what its symbols are, and how many actions you have left. Free.",
                {"type": "object", "properties": {}},
            ),
            ToolSpec(
                "act",
                f"Play 1 to {MAX_ACTIONS_PER_CALL} actions in order and show the board after each one. "
                "Stops early if the game is won or lost.",
                {
                    "type": "object",
                    "properties": {
                        "actions": {
                            "type": "array",
                            "items": {"type": "string", "enum": list(self._env.action_names())},
                            "minItems": 1,
                            "maxItems": MAX_ACTIONS_PER_CALL,
                        }
                    },
                    "required": ["actions"],
                },
            ),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "look":
                return text(f"{draw(self._env.view())}\n\n{LEGEND}\n{self._footer()}")
            case "act":
                return self._act(call.arguments.get("actions"))
            case other:
                return text(f"There is no tool called {other!r}.", is_error=True)

    def export(self) -> JsonObject:
        return {"actions": self._log}

    def _act(self, actions: object) -> ToolResult:
        names = self._env.action_names()
        if not isinstance(actions, list) or not 1 <= len(actions) <= MAX_ACTIONS_PER_CALL:
            return text(
                f"Nothing was played: `actions` must be a list of 1 to {MAX_ACTIONS_PER_CALL} actions.",
                is_error=True,
            )
        if any(action not in names for action in actions):
            return text(f"Nothing was played: the actions are {', '.join(names)}.", is_error=True)
        if self._env.status() is Status.WON:
            return text("Nothing was played: you have already won.")
        if len(self._log) >= ACTION_BUDGET:
            return text("Nothing was played: you have no actions left.")
        parts: list[str] = []
        for action in actions:
            result = self._env.step(Action(action))
            self._log.append(action)
            note = "" if result.changed else " (the board did not change)"
            parts.append(f"{action}{note}\n{draw(self._env.view())}")
            if result.status is Status.WON or (result.status is Status.LOST and result.changed):
                break
            if len(self._log) >= ACTION_BUDGET:
                break
        skipped = len(actions) - len(parts)
        if skipped:
            parts.append(f"Stopped early: the last {skipped} of your actions were not played.")
        return text("\n\n".join([*parts, self._footer()]))

    def _footer(self) -> str:
        left = ACTION_BUDGET - len(self._log)
        return f"{STATUS_TEXT[self._env.status()]} Actions left: {left} of {ACTION_BUDGET}."


if __name__ == "__main__":
    serve(PlaySession())
