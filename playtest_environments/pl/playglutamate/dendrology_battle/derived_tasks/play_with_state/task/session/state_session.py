"""The live battle as data. Messages name what is on screen and never explain how anything behaves."""

from __future__ import annotations

import json

from one_battle import BUTTON_NAMES, MAX_PRESSES_PER_CALL, OneBattle, budget_line, describe, valid_presses

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

# Select opens a page of text that the state does not hold, and the next press would only close it.
BUTTONS = tuple(name for name in BUTTON_NAMES if name != "select")

STATE = ToolSpec(
    "state",
    "Read what the screen shows now, as JSON. Free, and changes nothing.",
    {"type": "object", "properties": {}},
)
PRESS = ToolSpec(
    "press",
    f"Press 1 to {MAX_PRESSES_PER_CALL} buttons in order, then read the state once the game waits for a "
    "button again. Leaves out the rest of the list when the game moves on to a new choice or is over.",
    {
        "type": "object",
        "properties": {
            "buttons": {
                "type": "array",
                "items": {"type": "string", "enum": list(BUTTONS)},
                "minItems": 1,
                "maxItems": MAX_PRESSES_PER_CALL,
            }
        },
        "required": ["buttons"],
    },
)


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


class StateSession(GameSession):
    def __init__(self) -> None:
        self._battle = OneBattle()

    def tools(self) -> list[ToolSpec]:
        return [STATE, PRESS]

    def call(self, call: ToolCall) -> ToolResult:
        if call.tool == "state":
            return self._show(budget_line(self._battle.presses_left))
        if call.tool != "press":
            return text("No such tool.", is_error=True)
        buttons = call.arguments.get("buttons")
        if not valid_presses(buttons, BUTTONS):
            return text(
                f"Nothing was pressed: `buttons` must be a list of 1 to {MAX_PRESSES_PER_CALL} of these: "
                f"{', '.join(BUTTONS)}.",
                is_error=True,
            )
        return self._show(describe(self._battle.press(buttons), self._battle.presses_left))

    def export(self) -> JsonObject:
        return {"buttons": self._battle.log}

    def _show(self, note: str) -> ToolResult:
        return text(f"{json.dumps(self._battle.game.view(), indent=1)}\n\n{note}")


if __name__ == "__main__":
    serve(StateSession())
