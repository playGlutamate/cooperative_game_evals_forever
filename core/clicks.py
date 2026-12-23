"""A replay played with a mouse holds the clicks that did something. The attempt's log has the others too.

What is shown is put together from both, each time it is shown. Nothing that was recorded changes.
"""

import io
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw

from interfaces import Action, Replay, ReplayStep
from interfaces.serialization import JsonObject

NOTHING = "no effect"
TILE = 96  # what a tile measures on the screen that was clicked


def with_every_click(replay: Replay, log: Path) -> Replay:
    """The replay with the clicks that changed nothing, and with what the agent wrote before each click.

    It stays as it is if no step is a click, or if the log and the replay do not tell the same story.
    """
    if not log.is_file() or not any("click" in step.action.args for step in replay.steps):
        return replay
    try:
        steps = tuple(_merged(replay, log))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return replay
    return replace(replay, steps=steps)


def did_something(step: ReplayStep) -> bool:
    return "click" in step.action.args and not step.action.name.endswith(NOTHING)


def ring(png: bytes, place: list[int], name: str, columns: int) -> bytes:
    """A ring where the agent clicked: gold if that did something, broken and white if not.

    The undo and restart buttons are below the board, outside this picture.
    """
    with Image.open(io.BytesIO(png)) as image:
        picture = image.convert("RGB")
    scale = picture.width / (columns * TILE)
    x, y = (round(at * scale) for at in place)
    if y >= picture.height:
        return png
    draw, idle = ImageDraw.Draw(picture), name.endswith(NOTHING)
    for wide, ink in ((13, "#0b0d12"), (6, "#fbf8ef" if idle else "#ffd23f")):
        size, width = (26 + wide / 2) * scale, max(1, round(wide * scale))
        for start in range(0, 360, 45):
            box = (x - size, y - size, x + size, y + size)
            draw.arc(box, start, start + (25 if idle else 46), fill=ink, width=width)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _merged(replay: Replay, log: Path) -> Iterator[ReplayStep]:
    waiting = list(replay.steps)
    state, seen = replay.initial_state, ""
    for place, words, picture in _screens(log):
        if place is None:
            seen = picture
            continue
        if not seen:
            raise ValueError("the agent clicked before it saw the screen, so the first change is unknown")
        changed, seen = picture != seen, picture
        step = waiting[0] if waiting and waiting[0].action.args["click"] == place else None
        if step and _looks_different(state, step.state) == changed:
            waiting.pop(0)
            name = step.action.name if changed else f"{step.action.name}, {NOTHING}"
            state = step.state
            yield replace(step, action=replace(step.action, name=name), message=words)
        elif changed:
            raise ValueError("the screen changed, and the replay does not say how")
        else:
            yield ReplayStep(Action(NOTHING, args={"click": place}), state, words)
    if waiting:
        raise ValueError("the replay has a click that is not in the log")


def _screens(log: Path) -> Iterator[tuple[list[int] | None, str, str]]:
    """Each picture that the agent got: where it clicked, if it did, what it wrote before, and the hash."""
    said: list[str] = []
    asked: list[tuple[list[int], str]] = []
    for line in log.read_text(encoding="utf-8").split("\n"):
        entry = json.loads(line) if line else {}
        if entry.get("role") == "assistant" and "text" in entry:
            said.append(entry["text"].strip())
        elif entry.get("role") == "assistant" and entry["tool"] == "click":
            asked.append((_place(entry), "\n\n".join(said)))
            said = []
        elif entry.get("role") == "tool" and not entry["is_error"]:
            [picture] = [part["hash"] for part in entry["content"] if part["type"] == "image"]
            if entry["tool"] != "click":
                yield None, "", picture
                continue
            mine = next(n for n, (place, _) in enumerate(asked) if place == _place(entry))
            place, words = asked.pop(mine)
            yield place, words, picture


def _place(entry: JsonObject) -> list[int]:
    return [entry["arguments"]["x"], entry["arguments"]["y"]]


def _looks_different(before: JsonObject, after: JsonObject) -> bool:
    """The count of moves is not on the screen."""
    return {**before, "moves": 0} != {**after, "moves": 0}
