"""The controls that fit every game, with the same names in every engine: section 5 of PROTOCOL.md."""

from __future__ import annotations

import string
from collections.abc import Mapping
from typing import Any

KEYS = frozenset(
    [*string.ascii_lowercase, *string.digits]
    + [f"f{number}" for number in range(1, 13)]
    + ["up", "down", "left", "right", "space", "enter", "escape", "tab", "backspace", "delete", "insert"]
    + ["home", "end", "page_up", "page_down"]
    + ["shift", "ctrl", "alt", "right_shift", "right_ctrl", "right_alt"]
)
BUTTONS = tuple(
    "a b x y lb rb lt rt back start left_stick right_stick dpad_up dpad_down dpad_left dpad_right".split()
)

_OTHER_SPELLINGS = {
    " ": "space",
    "spacebar": "space",
    "return": "enter",
    "esc": "escape",
    "del": "delete",
    "ins": "insert",
    "pageup": "page_up",
    "pgup": "page_up",
    "pagedown": "page_down",
    "pgdn": "page_down",
    "control": "ctrl",
    "option": "alt",
} | {
    spelling: ("right_" if side == "right" else "") + key
    for key, names in {"shift": ["shift"], "ctrl": ["ctrl", "control"], "alt": ["alt"]}.items()
    for name in names
    for side in ("left", "right")
    for spelling in (f"{side}{name}", f"{side}_{name}", f"{name}{side}", f"{name}_{side}")
}


def key_name(spelling: str) -> str:
    """The protocol's name for a key written in another common way, such as `ArrowUp`."""
    name = spelling if spelling == " " else spelling.strip().lower().replace("-", "_") or spelling
    if spelling.strip() == "-":
        return "-"
    for prefix in ("arrow_", "arrow", "key_", "key", "digit"):
        rest = name.removeprefix(prefix)
        if rest != name and rest in KEYS:
            return rest
    if name.endswith("_arrow"):
        name = name.removesuffix("_arrow")
    return _OTHER_SPELLINGS.get(name, name)


def tidy_arguments(action: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """Arguments with every key in the protocol's spelling, so that no adapter has to know the others."""
    tidy = dict(arguments)
    keys = tidy.get("keys")
    if action == "press" and isinstance(keys, str):
        keys = [keys] if len(keys) == 1 else [part or "+" for part in keys.split("+")]
    if action == "press" and isinstance(keys, list):
        tidy["keys"] = [key_name(key) if isinstance(key, str) else key for key in keys]
    return tidy


def _action(name: str, description: str, required: list[str], **properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "arguments": {"type": "object", "properties": properties, "required": required},
    }


def _seconds(default: float) -> dict[str, Any]:
    return {
        "type": "number",
        "minimum": 0,
        "maximum": 10,
        "description": f"Game time; {default} if left out",
    }


_X = {"type": "number", "description": "Pixels from the left edge of the picture"}
_Y = {"type": "number", "description": "Pixels from the top edge of the picture"}
_BUTTON = {"type": "string", "enum": ["left", "right", "middle"]}
_STICK = {
    "type": "array",
    "items": {"type": "number", "minimum": -1, "maximum": 1},
    "minItems": 2,
    "maxItems": 2,
    "description": "[x, y] from -1 to 1. Up is +1",
}

STANDARD_ACTIONS: Mapping[str, dict[str, Any]] = {
    action["name"]: action
    for action in [
        _action(
            "press",
            "Hold keys down together for some time, then release them",
            ["keys"],
            keys={
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "description": "Such as a, 1, up, space, enter, escape, shift, f1",
            },
            seconds=_seconds(0.1),
        ),
        _action(
            "click",
            "Click at a place in the picture",
            ["x", "y"],
            x=_X,
            y=_Y,
            button=_BUTTON,
            double={"type": "boolean"},
            seconds=_seconds(0.1),
        ),
        _action("move_mouse", "Move the mouse pointer without a click", ["x", "y"], x=_X, y=_Y),
        _action(
            "drag",
            "Press the mouse button at one place, move, and release it at another",
            ["x", "y", "to_x", "to_y"],
            x=_X,
            y=_Y,
            to_x=_X,
            to_y=_Y,
            button=_BUTTON,
            seconds=_seconds(0.3),
        ),
        _action(
            "scroll",
            "Turn the mouse wheel over a place in the picture",
            ["x", "y"],
            x=_X,
            y=_Y,
            down={"type": "number", "description": "Notches; negative scrolls up"},
            right={"type": "number", "description": "Notches; negative scrolls left"},
        ),
        _action("type_text", "Type text on the keyboard", ["text"], text={"type": "string"}),
        _action(
            "gamepad",
            "Hold gamepad buttons and sticks for some time, then release them",
            [],
            buttons={"type": "array", "items": {"type": "string", "enum": list(BUTTONS)}},
            left=_STICK,
            right=_STICK,
            seconds=_seconds(0.1),
        ),
        _action(
            "wait",
            "Do nothing for some time",
            ["seconds"],
            seconds={"type": "number", "minimum": 0, "maximum": 60, "description": "Game time"},
        ),
    ]
}
"""Ready descriptions for `hello`. `input` is missing: only the engine knows the names in its input map."""
