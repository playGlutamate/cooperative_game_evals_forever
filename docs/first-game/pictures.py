"""Draws the pictures of docs/first-game.md from the game on that page.

uv run python docs/first-game/pictures.py
"""

from __future__ import annotations

import io
import itertools
import json
import sys
import tempfile
from pathlib import Path

from follow import REPO, write
from PIL import Image

OUTPUT = REPO / "docs" / "media" / "first-game"
FRAME_MS, REST_MS, WIN_MS = 40, 320, 2600
GAP = 12


def picture(png: bytes) -> Image.Image:
    return Image.open(io.BytesIO(png)).convert("RGB")


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        written = write("ada", Path(folder))
        solution = json.loads(next(p for p in written if p.name == "actions.json").read_text("utf-8"))
        sys.path[:0] = [str(next(p for p in written if p.name == "ice_fox.py").parent), str(REPO)]
        from ice_fox import DAWN, IceFox
        from ice_fox_picture import paint

        from interfaces import Action

        game = IceFox()
        states = [game.state()]
        states += [game.step(Action(call["arguments"]["move"])).state for call in solution]

        frames, times = [picture(paint(states[0]))], [900]
        for before, after in itertools.pairwise(states):
            (x, y), (to_x, to_y) = before["fox"], after["fox"]
            tiles = abs(to_x - x) + abs(to_y - y)
            for part in range(1, 2 * tiles):
                share = part / (2 * tiles)
                fox = [x + (to_x - x) * share, y + (to_y - y) * share]
                # A firefly stays until the fox has reached it.
                passed = [[round(x + (to_x - x) * i / tiles), round(y + (to_y - y) * i / tiles)]
                          for i in range(part // 2 + 1)]  # fmt: skip
                left = [f for f in before["fireflies"] if f not in passed]
                frames.append(picture(paint({**after, "fox": fox, "fireflies": left})))
                times.append(FRAME_MS)
            frames.append(picture(paint(after)))
            times.append(REST_MS)
        times[-1] = WIN_MS

        lit = next(s for s in states if not s["fireflies"])
        dawn = {**states[2], "moves": DAWN}
        four = [picture(paint(state)) for state in (states[0], states[2], lit, dawn)]

    OUTPUT.mkdir(parents=True, exist_ok=True)
    # One palette for the whole film, made from its most different pictures, so that colours never flicker.
    width, height = four[0].size
    sheet = Image.new("RGB", (width, height * 3))
    for i, frame in enumerate((frames[0], frames[len(frames) // 2], frames[-1])):
        sheet.paste(frame, (0, i * height))
    palette = sheet.quantize(colors=255)
    small = [f.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
    small[0].save(OUTPUT / "ice_fox.gif", save_all=True, append_images=small[1:], duration=times, loop=0)

    grid = Image.new("RGB", (2 * width + GAP, 2 * height + GAP), "white")
    for i, frame in enumerate(four):
        grid.paste(frame, (i % 2 * (width + GAP), i // 2 * (height + GAP)))
    grid.save(OUTPUT / "states.png", optimize=True)


if __name__ == "__main__":
    main()
