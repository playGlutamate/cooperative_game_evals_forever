"""Fast checks without Docker of what the agent sees. The battle and its grader are tested in play_with_state,
which also checks that both tasks hold the same copies."""

import base64
import importlib.util
import io
import json
import os
import re
import sys
from pathlib import Path

import pytest
from PIL import Image

TASK = Path(__file__).resolve().parent.parent / "task"
sys.path[:0] = [str(TASK / "shared"), str(TASK.parents[2] / "environment")]

from dendrology_battle.emulator import HEIGHT, WIDTH, library_path  # noqa: E402
from dendrology_battle.env import DendrologyBattle  # noqa: E402

if not library_path().is_file() and not os.environ.get("CI"):
    pytest.skip("build the emulator first", allow_module_level=True)

_spec = importlib.util.spec_from_file_location("image_session", TASK / "session" / "image_session.py")
session = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(session)

from interfaces import Action, ImageContent, TextContent, ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
NOTE = re.compile(
    r"(Pressed \d+ of \d+\."
    r"( Left out \d+, because (the game had moved on to a new choice|the game was over)\.)?\n)?"
    r"Presses left: \d+ of 120\."
)


def shown(result):
    """The picture. The words beside it may only count presses."""
    image, note = result.content
    assert isinstance(image, ImageContent) and isinstance(note, TextContent)
    assert NOTE.fullmatch(note.text)
    return Image.open(io.BytesIO(base64.b64decode(image.data_base64))).convert("RGB")


def test_pictures_are_the_screen_with_square_pixels():
    live, game = session.ImageSession(), DendrologyBattle()
    for entry in SOLUTION:
        picture = shown(live.call(ToolCall.from_json(entry)))
        for button in entry["arguments"]["buttons"]:
            game.step(Action(button))
        screen = Image.frombytes("RGB", (WIDTH, HEIGHT), game.picture())
        assert picture.size == (WIDTH * session.SCALE, HEIGHT * session.SCALE)
        assert picture.tobytes() == screen.resize(picture.size, Image.Resampling.NEAREST).tobytes()
    after = live.call(ToolCall("press", {"buttons": ["a"]}))
    assert shown(after).tobytes() == picture.tobytes()
    assert "Pressed 0 of 1" in after.content[1].text


def test_nothing_but_the_picture_is_about_the_game():
    live = session.ImageSession()
    words = [(TASK / "instruction.md").read_text(encoding="utf-8")]
    words.append(json.dumps([tool.to_json() for tool in live.tools()]))
    for call in (
        ToolCall("state"),
        ToolCall("press"),
        ToolCall("press", {"buttons": ["root"]}),
        ToolCall("press", {"buttons": ["a"] * 11}),
    ):
        result = live.call(call)
        assert result.is_error
        words += [c.text for c in result.content]
    hints = r"\b(dendro\w*|pine|ginkgo|tree|root\w*|sap|vigor|turns?|foe|attack|json|state|seed|rom|0x\w+)\b"
    assert not re.search(hints, "\n".join(words), re.IGNORECASE)
    assert live.export() == {"buttons": []}


def test_looking_changes_nothing():
    live = session.ImageSession()
    first = shown(live.call(ToolCall("look")))
    assert first.tobytes() == shown(live.call(ToolCall("look"))).tobytes()
    assert live.export() == {"buttons": []}
