"""Turns launches into a GIF: every flight animated, fast enough to watch."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from PIL import Image

from interfaces.environment import Action
from interfaces.serialization import JsonObject
from perihelion.env import LEVELS, PerihelionEnv, flight
from perihelion.physics import Body
from perihelion.render import planet, render

FRAME_MS = 50
STEPS_PER_FRAME = 18
HOLD_MS = 1500


def plan(launches: Sequence[tuple[float, float]], first_level: int) -> Iterator[tuple[JsonObject, int]]:
    """Every frame to draw, as (state, step)."""
    env = PerihelionEnv(first_level)
    for angle, power in launches:
        env.step(Action("next"))
        env.step(Action("launch", args={"angle": angle, "power": power}))
        state = env.state()
        last = state["launches"][-1]
        end = len(flight(state["level"] - 1, last["angle"], last["power"]).path) - 1
        yield from ((state, step) for step in range(0, end, STEPS_PER_FRAME))
        yield state, end


def draw(width: int, frame: tuple[JsonObject, int]) -> Image.Image:
    return render(*frame).resize((width, round(width * 9 / 16)), Image.Resampling.LANCZOS)


def write_gif(
    path: Path, launches: Sequence[tuple[float, float]], first_level: int = 1, width: int = 640
) -> None:
    shots = list(plan(launches, first_level))
    if not shots:
        raise ValueError("no launches to film")
    with ProcessPoolExecutor() as pool:
        film = list(pool.map(partial(draw, width), shots, chunksize=4))
    # The last frame of a flight stays up for a moment.
    ends = [after is None or after[1] == 0 for after in [*shots[1:], None]]
    save_gif(path, film, ends, LEVELS[shots[0][0]["level"] - 1].bodies)


def save_gif(path: Path, film: Sequence[Image.Image], ends: Sequence[bool], bodies: Sequence[Body]) -> None:
    """One palette for the whole film, so the sky does not flicker, and no dithering, so it stays small."""
    picks = film[:: max(1, len(film) // 12)]
    width, height = film[0].size
    strip = Image.new("RGB", (width, height * len(picks)))
    for i, picture in enumerate(picks):
        strip.paste(picture, (0, i * height))
        # Planets are small, so show each one large as well, or its colours would be left out.
        for j, body in enumerate(bodies):
            ball = planet(body.look, 40)
            strip.paste(ball, (j * ball.width, i * height), ball)
    palette = strip.quantize(255, Image.Quantize.MEDIANCUT)
    indexed = [picture.quantize(palette=palette, dither=Image.Dither.NONE) for picture in film]
    times = [HOLD_MS if end else FRAME_MS for end in ends]
    indexed[0].save(path, save_all=True, append_images=indexed[1:], duration=times, loop=0)
