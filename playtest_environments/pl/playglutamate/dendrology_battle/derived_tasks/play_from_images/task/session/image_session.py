"""The live game: a picture out, buttons in. Words never say anything about the game itself."""

from __future__ import annotations

import base64

from dendrology_battle.emulator import HEIGHT, WIDTH
from dendrology_battle.png import encode_png
from one_battle import BUTTON_NAMES, MAX_PRESSES_PER_CALL, OneBattle, budget_line, describe, valid_presses

from core.session import GameSession, serve
from interfaces import ImageContent, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

SCALE = 4

LOOK = ToolSpec("look", "Look at the screen. Free.", {"type": "object", "properties": {}})
PRESS = ToolSpec(
    "press",
    f"Press 1 to {MAX_PRESSES_PER_CALL} buttons in order, then look at the screen once the game waits for a "
    "button again. Leaves out the rest of the list when the game moves on to a new choice or is over.",
    {
        "type": "object",
        "properties": {
            "buttons": {
                "type": "array",
                "items": {"type": "string", "enum": list(BUTTON_NAMES)},
                "minItems": 1,
                "maxItems": MAX_PRESSES_PER_CALL,
            }
        },
        "required": ["buttons"],
    },
)


def enlarge(rgb: bytes) -> bytes:
    """Every pixel becomes a square of SCALE by SCALE, so nothing is blurred."""
    out = bytearray()
    for start in range(0, len(rgb), WIDTH * 3):
        row = rgb[start : start + WIDTH * 3]
        out += b"".join(row[x : x + 3] * SCALE for x in range(0, len(row), 3)) * SCALE
    return bytes(out)


def error(message: str) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=True)


class ImageSession(GameSession):
    def __init__(self) -> None:
        self._battle = OneBattle()

    def tools(self) -> list[ToolSpec]:
        return [LOOK, PRESS]

    def call(self, call: ToolCall) -> ToolResult:
        if call.tool == "look":
            return self._show(budget_line(self._battle.presses_left))
        if call.tool != "press":
            return error("No such tool.")
        buttons = call.arguments.get("buttons")
        if not valid_presses(buttons, BUTTON_NAMES):
            return error(
                f"Nothing was pressed: `buttons` must be a list of 1 to {MAX_PRESSES_PER_CALL} of these: "
                f"{', '.join(BUTTON_NAMES)}."
            )
        return self._show(describe(self._battle.press(buttons), self._battle.presses_left))

    def export(self) -> JsonObject:
        return {"buttons": self._battle.log}

    def _show(self, note: str) -> ToolResult:
        png = encode_png(enlarge(self._battle.game.picture()), WIDTH * SCALE, HEIGHT * SCALE)
        return ToolResult((ImageContent(base64.b64encode(png).decode()), TextContent(note)))


if __name__ == "__main__":
    serve(ImageSession())
