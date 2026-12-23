"""Step on the numbered stones in order. The same seed and actions always give the same game."""

from __future__ import annotations

import io
import random

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

WIDTH, HEIGHT, STONES = 7, 5, 3
START = (3, 2)
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
TILE = 48


class XxClassxX(GameEnvironment):
    def __init__(self) -> None:
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        cells = [(x, y) for y in range(HEIGHT) for x in range(WIDTH) if (x, y) != START]
        # Its own generator, so that nothing else can change which stones a seed gives.
        self._stones = random.Random(seed).sample(cells, STONES)
        self._player = START
        self._found = 0
        self._moves = 0
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name not in DIRECTIONS:
            raise ValueError(f"unknown action {action.name!r}")
        before, found = self._player, self._found
        if self.status() is Status.PLAYING:
            dx, dy = DIRECTIONS[action.name]
            x, y = before[0] + dx, before[1] + dy
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                self._player = (x, y)
            self._moves += 1
            if self._player == self._stones[self._found]:
                self._found += 1
        message = f"You found stone {self._found}." if self._found > found else ""
        return StepResult(self.state(), self.status(), self._player != before, message)

    def state(self) -> JsonObject:
        return {
            "player": list(self._player),
            "stones": [list(stone) for stone in self._stones],
            "found": self._found,
            "moves": self._moves,
        }

    def load_state(self, state: JsonObject) -> None:
        self._player = (state["player"][0], state["player"][1])
        self._stones = [(x, y) for x, y in state["stones"]]
        self._found = state["found"]
        self._moves = state["moves"]

    def status(self) -> Status:
        return Status.WON if self._found == STONES else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return tuple(DIRECTIONS)

    def render_png(self) -> bytes:
        # Imported here, so that containers can play without Pillow.
        from PIL import Image, ImageDraw, ImageFont

        picture = Image.new("RGB", (WIDTH * TILE, HEIGHT * TILE), "#2f6b4f")
        draw = ImageDraw.Draw(picture)
        font = ImageFont.load_default(TILE // 2)
        for number, (x, y) in enumerate(self._stones, 1):
            colour = "#5b7d6d" if number <= self._found else "#e8e2d0"
            draw.ellipse((x * TILE + 4, y * TILE + 4, x * TILE + 43, y * TILE + 43), fill=colour)
            middle = (x * TILE + TILE // 2, y * TILE + TILE // 2)
            draw.text(middle, str(number), "#222222", font, anchor="mm")
        x, y = self._player
        draw.rectangle((x * TILE + 14, y * TILE + 14, x * TILE + 33, y * TILE + 33), fill="#f47230")
        out = io.BytesIO()
        picture.save(out, "PNG")
        return out.getvalue()
