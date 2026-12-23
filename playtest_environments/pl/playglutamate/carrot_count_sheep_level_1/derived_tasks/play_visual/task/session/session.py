"""The live game: pixels out, clicks in."""

from __future__ import annotations

import base64
import io

from carrot_count_sheep.render import draw
from PIL import Image, ImageDraw, ImageFont
from play_visual_game import BOARD, BUTTONS, HEIGHT, WIDTH, MouseGame, is_on_screen

from core.session import GameSession, serve
from interfaces import ImageContent, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

BAR = (32, 34, 40)
BUTTON = (225, 225, 230)
BANNERS = {Status.WON: ("YOU WIN!", (30, 140, 60)), Status.LOST: ("YOU LOST", (190, 40, 40))}
BANNER_BOX = (368, BOARD + 16, WIDTH - 16, HEIGHT - 16)
COLOURS = 128

SCREENSHOT = ToolSpec("screenshot", "Look at the screen.", {"type": "object", "properties": {}})
CLICK = ToolSpec(
    "click",
    "Click once at a pixel position, then look at the screen.",
    {
        "type": "object",
        "properties": {
            "x": {"type": "integer", "minimum": 0, "maximum": WIDTH - 1},
            "y": {"type": "integer", "minimum": 0, "maximum": HEIGHT - 1},
        },
        "required": ["x", "y"],
    },
)


def draw_screen(game: MouseGame) -> Image.Image:
    screen = Image.new("RGB", (WIDTH, HEIGHT), BAR)
    screen.paste(draw(game.env.view()).convert("RGB"), (0, 0))
    pen = ImageDraw.Draw(screen)
    font = ImageFont.load_default(size=32)

    def label(box: tuple[int, int, int, int], text: str, fill: tuple[int, int, int], ink: str) -> None:
        left, top, right, bottom = box
        pen.rectangle((left, top, right - 1, bottom - 1), fill=fill)
        pen.text(((left + right) / 2, (top + bottom) / 2), text, fill=ink, font=font, anchor="mm")

    for name, box in BUTTONS.items():
        label(box, name.capitalize(), BUTTON, "black")
    banner = BANNERS.get(game.env.status())
    if banner:
        label(BANNER_BOX, *banner, "white")
    return screen


def screen_png(game: MouseGame) -> bytes:
    out = io.BytesIO()
    draw_screen(game).quantize(COLOURS, dither=Image.Dither.NONE).save(out, "PNG", optimize=True)
    return out.getvalue()


class PlayVisualSession(GameSession):
    def __init__(self) -> None:
        self._game = MouseGame()

    def tools(self) -> list[ToolSpec]:
        return [SCREENSHOT, CLICK]

    def call(self, call: ToolCall) -> ToolResult:
        if call.tool == "click":
            x, y = call.arguments.get("x"), call.arguments.get("y")
            if not is_on_screen(x, y):
                message = f"x must be a whole number from 0 to {WIDTH - 1} and y from 0 to {HEIGHT - 1}."
                return ToolResult((TextContent(message),), is_error=True)
            self._game.click(x, y)
        elif call.tool != "screenshot":
            return ToolResult((TextContent("No such tool."),), is_error=True)
        image = ImageContent(base64.b64encode(screen_png(self._game)).decode())
        return ToolResult((image, TextContent(f"Clicks left: {self._game.clicks_left}")))

    def export(self) -> JsonObject:
        return {"clicks": [list(c) for c in self._game.clicks]}


if __name__ == "__main__":
    serve(PlayVisualSession())
