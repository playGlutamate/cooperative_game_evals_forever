"""The live game. The agent sees pictures and the ring count, never the numbers behind them."""

from __future__ import annotations

import base64
import io

from by_eye_rules import LAUNCH_BUDGET, move_on, play
from perihelion.env import LEVELS, PerihelionEnv
from perihelion.render import render
from PIL import Image

from core.session import GameSession, serve
from interfaces import Content, ImageContent, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

PICTURE = (1280, 720)
ENDS = {
    "cleared": "Every ring threaded. Level cleared!",
    "crashed": "The comet crashed.",
    "lost": "The comet drifted too far away.",
    "faded": "Time ran out.",
}


class ByEyeSession(GameSession):
    def __init__(self) -> None:
        self._env = PerihelionEnv()
        self._log: list[list[float]] = []

    def tools(self) -> list[ToolSpec]:
        number = {"type": "number"}
        return [
            ToolSpec(
                "look", "Show the level and your last flight. Free.", {"type": "object", "properties": {}}
            ),
            ToolSpec(
                "launch",
                "Throw one comet. Angle in degrees anticlockwise from the right, power from 0 to 100.",
                {
                    "type": "object",
                    "properties": {
                        "angle": {**number, "minimum": -360, "maximum": 360},
                        "power": {**number, "minimum": 0, "maximum": 100},
                    },
                    "required": ["angle", "power"],
                },
            ),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "look":
                return ToolResult((self._picture(), self._footer()))
            case "launch":
                return self._launch(call.arguments)
            case other:
                return ToolResult((TextContent(f"There is no tool called {other!r}."),), is_error=True)

    def export(self) -> JsonObject:
        return {"launches": self._log}

    def _launch(self, arguments: JsonObject) -> ToolResult:
        if self._env.status() is Status.WON:
            return ToolResult((TextContent("You have already won."),))
        if len(self._log) >= LAUNCH_BUDGET:
            return ToolResult((TextContent("You have no launches left."),))
        try:
            result = play(self._env, arguments.get("angle"), arguments.get("power"))
        except ValueError as error:
            return ToolResult((TextContent(f"Nothing was launched: {error}."),), is_error=True)
        launch = result.state["launches"][-1]
        self._log.append([launch["angle"], launch["power"]])
        total = len(LEVELS[launch["level"] - 1].rings)
        words = f"{len(launch['rings'])} of {total} rings. {ENDS[launch['end']]}"
        content: list[Content] = [self._picture(), TextContent(words)]
        if move_on(self._env):
            content += [TextContent("The next level:"), self._picture()]
        return ToolResult((*content, self._footer()))

    def _picture(self) -> ImageContent:
        out = io.BytesIO()
        picture = render(self._env.state()).resize(PICTURE, Image.Resampling.LANCZOS)
        picture.save(out, "JPEG", quality=90)
        return ImageContent(base64.b64encode(out.getvalue()).decode(), "image/jpeg")

    def _footer(self) -> TextContent:
        won = "You won the game! " if self._env.status() is Status.WON else ""
        left = LAUNCH_BUDGET - len(self._log)
        level = self._env.state()["level"]
        return TextContent(f"{won}Level {level} of {len(LEVELS)}. Launches left: {left} of {LAUNCH_BUDGET}.")


if __name__ == "__main__":
    serve(ByEyeSession())
