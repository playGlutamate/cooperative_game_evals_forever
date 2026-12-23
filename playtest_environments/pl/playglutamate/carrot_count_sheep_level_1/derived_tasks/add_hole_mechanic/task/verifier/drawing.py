"""Compare the submission's pictures with the reference's, tile by tile."""

from __future__ import annotations

import base64
import binascii
from itertools import combinations

from carrot_count_sheep.env import CarrotCountSheepEnv
from carrot_count_sheep.render import TILE, draw
from PIL import Image, ImageChops

from interfaces.serialization import JsonObject, JsonValue

# Share of a hole's tile that must match ours, and how far a colour may be off. Leaves room for rounding only.
TILE_MATCH = 0.97
COLOUR_SLACK = 40
BOARD = ["#~..P", ".....", "..P.."]


def _state(sheep: list[list[int]], holes: list[list[int]], players: list[list[int]]) -> JsonObject:
    return {
        **CarrotCountSheepEnv().state(),
        "grid": BOARD,
        "sheep": sheep,
        "holes": holes,
        "players": players,
    }


# One hole of every value, next to every other kind of tile and sprite.
WITH_HOLES = [
    _state([[2, 0, value], [1, 2, 12]], [[3, 1, value], [0, 1, 10 - value]], [[1, 1], [4, 2]])
    for value in range(1, 10)
]
WITHOUT_HOLES = [
    CarrotCountSheepEnv().state(),
    _state([[2, 0, 7], [3, 0, 25]], [], [[0, 1], [1, 1], [2, 1], [3, 1]]),
]


def cases(states: list[JsonObject]) -> list[JsonObject]:
    return [{"op": "render", "state": state} for state in states]


def picture(answer: JsonValue, state: JsonObject) -> Image.Image | None:
    size = (len(state["grid"][0]) * TILE, len(state["grid"]) * TILE)
    try:
        claimed, pixels = answer
        if claimed != list(size):
            return None
        return Image.frombytes("RGB", size, base64.b64decode(pixels, validate=True))
    except (ValueError, TypeError, KeyError, binascii.Error):
        return None


def tile(image: Image.Image, x: int, y: int) -> Image.Image:
    return image.crop((x * TILE, y * TILE, (x + 1) * TILE, (y + 1) * TILE))


def matches(ours: Image.Image, theirs: Image.Image) -> float:
    """Share of pixels where no channel is off by more than the slack."""
    red, green, blue = ImageChops.difference(ours, theirs).split()
    worst = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return sum(worst.histogram()[: COLOUR_SLACK + 1]) / (TILE * TILE)


def holes_problem(answers: list[JsonValue]) -> str:
    """Empty when every hole looks right."""
    seen: dict[int, bytes] = {}
    for state, answer in zip(WITH_HOLES, answers, strict=True):
        theirs, ours = picture(answer, state), draw(state).convert("RGB")
        if theirs is None:
            return "no picture of a board with holes"
        for x, y, value in state["holes"]:
            share = matches(tile(ours, x, y), tile(theirs, x, y))
            if share < TILE_MATCH:
                return f"a hole of value {value} matches the described picture on {share:.0%} of its tile"
            seen[value] = tile(theirs, x, y).tobytes()
    if any(seen[a] == seen[b] for a, b in combinations(seen, 2)):
        return "holes of different values look the same"
    return ""


def rest_problem(answers: list[JsonValue], states: list[JsonObject]) -> str:
    """Empty when everything except the holes is pixel for pixel what it was."""
    for state, answer in zip(states, answers, strict=True):
        theirs, ours = picture(answer, state), draw(state).convert("RGB")
        if theirs is None:
            return "no picture"
        hidden = Image.new("RGB", (TILE, TILE))
        for x, y, _ in state["holes"]:
            for image in (theirs, ours):
                image.paste(hidden, (x * TILE, y * TILE))
        if theirs.tobytes() != ours.tobytes():
            return "something other than a hole changed"
    return ""
