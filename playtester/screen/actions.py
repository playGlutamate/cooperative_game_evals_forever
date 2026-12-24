"""What a player can do on a screen: the actions as they are offered, and the plain steps that each one
becomes."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import partial
from typing import Any

from ..controls import BUTTONS, key_name
from .body import Body, Pad
from .keys import KEYS

Json = dict[str, Any]

TAP = 0.1
DRAG = 0.3
LONGEST = 60.0  # seconds of game time in one action
LONGEST_HOLD = 10.0
_MOST_STEPS = 50


class Refused(Exception):
    """The action makes no sense. The message is a sentence for the player. Nothing was done."""


@dataclass(frozen=True)
class Step:
    """One thing the hands do, and then the time that passes."""

    do: Callable[[Body], None]
    seconds: float = 0.0


def _nothing(_body: Body) -> None:
    return


# ---- reading arguments ----


class _Arguments:
    """The arguments of one action, with an error for the player for each mistake."""

    def __init__(self, action: str, given: Json, size: tuple[int, int]) -> None:
        self.action, self.given, self.size = action, given, size

    def only(self, *names: str) -> None:
        wrong = [name for name in self.given if name not in names]
        if wrong:
            known = ", ".join(names) or "no arguments"
            raise Refused(f"`{self.action}` does not know `{wrong[0]}`. It takes {known}.")

    def number(self, name: str, default: float | None = None, low: float = -1e9, high: float = 1e9) -> float:
        value = self.given.get(name, default)
        if value is None:
            raise Refused(f"`{self.action}` needs `{name}`.")
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise Refused(f"`{name}` must be a number, not {value!r}.")
        if not low <= value <= high:
            raise Refused(f"`{name}` must be from {low:g} to {high:g}, not {value:g}.")
        return float(value)

    def seconds(self, default: float | None, most: float = LONGEST_HOLD) -> float:
        return self.number("seconds", default, 0, most)

    def place(self, x: str = "x", y: str = "y") -> tuple[int, int]:
        width, height = self.size
        return round(self.number(x, low=0, high=width - 1)), round(self.number(y, low=0, high=height - 1))

    def choice(self, name: str, choices: Iterable[str], default: str) -> str:
        value = self.given.get(name, default)
        if value not in tuple(choices):
            raise Refused(f"`{name}` must be one of {', '.join(choices)}, not {value!r}.")
        return str(value)

    def names(self, name: str) -> list[str]:
        value = self.given.get(name, [])
        value = [value] if isinstance(value, str) else value
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise Refused(f"`{name}` must be a list of names.")
        return value

    def keys(self) -> list[str]:
        found = []
        for text in self.names("keys"):
            key = key_name(text)
            if key not in KEYS and not (len(key) == 1 and key.isprintable()):
                raise Refused(
                    f"There is no key {text!r}. Keys are a to z, 0 to 9, f1 to f12, up, space, enter, ..."
                )
            if key not in found:
                found.append(key)
        if not found:
            raise Refused(f'`{self.action}` needs `keys`, such as ["space"].')
        return found

    def stick(self, name: str) -> tuple[float, float]:
        value = self.given.get(name, [0, 0])
        good = isinstance(value, list) and len(value) == 2
        if not good or not all(isinstance(part, int | float) and -1 <= part <= 1 for part in value):
            raise Refused(f"`{name}` must be [x, y] with numbers from -1 to 1, where up is +1.")
        return float(value[0]), float(value[1])


# ---- actions ----


def _key(name: str, *, down: bool) -> Callable[[Body], None]:
    if name not in KEYS:
        return lambda body: body.character(name, down=down)
    return lambda body: body.key(name, down=down)


def _press(a: _Arguments) -> list[Step]:
    a.only("keys", "seconds")
    keys, seconds = a.keys(), a.seconds(TAP)
    steps = [Step(_key(key, down=True)) for key in keys]
    steps.append(Step(_nothing, seconds))
    return steps + [Step(_key(key, down=False)) for key in reversed(keys)]


def _hold(a: _Arguments) -> list[Step]:
    a.only("keys")
    return [Step(_key(key, down=True)) for key in a.keys()]


def _release(a: _Arguments) -> list[Step]:
    a.only("keys")
    return [Step(_key(key, down=False)) for key in a.keys()]


def _button(name: str, *, down: bool, clicks: int = 1) -> Callable[[Body], None]:
    return lambda body: body.button(name, down=down, clicks=clicks)


def _to(x: int, y: int) -> Callable[[Body], None]:
    return lambda body: body.move(x, y)


def _click(a: _Arguments) -> list[Step]:
    a.only("x", "y", "button", "double", "seconds")
    x, y = a.place()
    button, seconds = a.choice("button", ("left", "right", "middle"), "left"), a.seconds(TAP)
    # The game must see the mouse arrive before it sees the click, or it clicks on what was under the mouse
    # before.
    steps = [Step(_to(x, y), 0.03)]
    for clicks in (1, 2) if a.given.get("double") else (1,):
        steps += [
            Step(_button(button, down=True, clicks=clicks), seconds if clicks == 1 else TAP),
            Step(_button(button, down=False, clicks=clicks), 0.05),
        ]
    return steps


def _move_mouse(a: _Arguments) -> list[Step]:
    a.only("x", "y")
    return [Step(_to(*a.place()), TAP)]


def _drag(a: _Arguments) -> list[Step]:
    a.only("x", "y", "to_x", "to_y", "button", "seconds")
    (x, y), (to_x, to_y) = a.place(), a.place("to_x", "to_y")
    button, seconds = a.choice("button", ("left", "right", "middle"), "left"), a.seconds(DRAG)
    parts = max(4, min(40, round(seconds / 0.03)))
    steps = [Step(_to(x, y), 0.03), Step(_button(button, down=True), 0.05)]
    for part in range(1, parts + 1):
        at = part / parts
        steps.append(Step(_to(round(x + (to_x - x) * at), round(y + (to_y - y) * at)), seconds / parts))
    return [*steps, Step(_nothing, 0.05), Step(_button(button, down=False), 0.03)]


def _push(body: Body, by: tuple[int, int]) -> None:
    body.move_by(*by)


def _look(a: _Arguments) -> list[Step]:
    a.only("right", "down", "seconds")
    right, down = round(a.number("right", 0, -5000, 5000)), round(a.number("down", 0, -5000, 5000))
    if not right and not down:
        raise Refused("`look` needs `right`, `down` or both, in pixels.")
    seconds = a.seconds(0.2)
    parts = max(2, min(40, round(seconds / 0.03)))
    steps, done = [], (0, 0)
    for part in range(1, parts + 1):
        goal = (round(right * part / parts), round(down * part / parts))
        by = (goal[0] - done[0], goal[1] - done[1])
        steps.append(Step(partial(_push, by=by), seconds / parts))
        done = goal
    return steps


def _scroll(a: _Arguments) -> list[Step]:
    a.only("x", "y", "down", "right")
    x, y = a.place()
    right, down = round(a.number("right", 0, -50, 50)), round(a.number("down", 0, -50, 50))
    if not right and not down:
        raise Refused("`scroll` needs `down` or `right`: a number of notches, negative for up and left.")
    return [Step(_to(x, y), 0.03), Step(lambda body: body.wheel(right, down), 0.05)]


def _letter(body: Body, letter: str, *, down: bool) -> None:
    body.character(letter, down=down)


def _type_text(a: _Arguments) -> list[Step]:
    a.only("text")
    text = a.given.get("text")
    if not isinstance(text, str) or not text or len(text) > 500:
        raise Refused("`type_text` needs `text`, from 1 to 500 letters.")
    if any(not letter.isprintable() and letter != "\n" for letter in text):
        raise Refused("`type_text` types letters only. For other keys, use `press`.")
    steps = []
    for letter in text:
        steps.append(Step(partial(_letter, letter=letter, down=True), 0.02))
        steps.append(Step(partial(_letter, letter=letter, down=False), 0.02))
    return steps


def _gamepad(a: _Arguments) -> list[Step]:
    a.only("buttons", "left", "right", "seconds")
    buttons = a.names("buttons")
    for button in buttons:
        if button not in BUTTONS:
            raise Refused(f"A gamepad has no button {button!r}. It has {', '.join(BUTTONS)}.")
    state = Pad(frozenset(buttons), a.stick("left"), a.stick("right"))
    return [Step(lambda body: body.pad(state), a.seconds(TAP)), Step(lambda body: body.pad(Pad()))]


def _wait(a: _Arguments) -> list[Step]:
    a.only("seconds")
    return [Step(_nothing, a.seconds(None, LONGEST))]


_PLAIN: dict[str, Callable[[_Arguments], list[Step]]] = {
    "press": _press,
    "click": _click,
    "move_mouse": _move_mouse,
    "look": _look,
    "drag": _drag,
    "scroll": _scroll,
    "type_text": _type_text,
    "gamepad": _gamepad,
    "wait": _wait,
}
_IN_DO: dict[str, Callable[[_Arguments], list[Step]]] = {**_PLAIN, "hold": _hold, "release": _release}


def _do(a: _Arguments) -> list[Step]:
    a.only("steps")
    given = a.given.get("steps")
    if not isinstance(given, list) or not 1 <= len(given) <= _MOST_STEPS:
        raise Refused(f"`do` needs `steps`: a list of 1 to {_MOST_STEPS} steps.")
    steps: list[Step] = []
    held: list[str] = []
    for number, one in enumerate(given, 1):
        if not isinstance(one, dict) or one.get("action") not in _IN_DO:
            raise Refused(f"Step {number} needs `action`, one of {', '.join(_IN_DO)}.")
        name = one["action"]
        arguments = _Arguments(name, {key: value for key, value in one.items() if key != "action"}, a.size)
        try:
            steps += _IN_DO[name](arguments)
        except Refused as error:
            raise Refused(f"Step {number}: {error}") from error
        if name in ("hold", "release"):
            keys = arguments.keys()
            held = [key for key in held if key not in keys] + (keys if name == "hold" else [])
    steps += [Step(_key(key, down=False)) for key in reversed(held)]
    if sum(step.seconds for step in steps) > LONGEST:
        raise Refused(f"These steps take more than {LONGEST:g} seconds of game time. Do fewer at once.")
    return steps


def steps_for(name: str, arguments: Json, size: tuple[int, int], *, gamepad: bool) -> list[Step]:
    """What the hands do for this action. Raises Refused, and then nothing has happened."""
    if name == "gamepad" and not gamepad:
        raise Refused("This game has no gamepad here.")
    if name != "do" and name not in _PLAIN:
        raise Refused(f"There is no action {name!r}.")
    return (_do if name == "do" else _PLAIN[name])(_Arguments(name, arguments, size))


# ---- how they are offered ----


def _schema(required: list[str], **properties: Json) -> Json:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


def offered(size: tuple[int, int], *, gamepad: bool) -> list[Json]:
    """The list of actions for `hello`."""
    width, height = size

    def across(about: str) -> Json:
        return {"type": "integer", "minimum": 0, "maximum": width - 1, "description": about}

    def along(about: str) -> Json:
        return {"type": "integer", "minimum": 0, "maximum": height - 1, "description": about}

    def seconds(default: float, about: str = "How long it is held, in seconds of game time") -> Json:
        return {
            "type": "number",
            "minimum": 0,
            "maximum": LONGEST_HOLD,
            "default": default,
            "description": about,
        }

    keys = {
        "type": "array",
        "items": {"type": "string"},
        "minItems": 1,
        "description": 'Held together, such as ["right", "space"]. Names: a to z, 0 to 9, up, down, left, '
        "right, space, enter, escape, tab, backspace, shift, ctrl, alt, f1 to f12, page_up, page_down, home",
    }
    button = {"type": "string", "enum": ["left", "right", "middle"], "default": "left"}
    stick = {
        "type": "array",
        "items": {"type": "number", "minimum": -1, "maximum": 1},
        "minItems": 2,
        "maxItems": 2,
    }
    x, y = (
        across("Pixels from the left edge of the picture"),
        along("Pixels from the top edge of the picture"),
    )
    actions = [
        ("press", "Hold keys together, then let them go", _schema(["keys"], keys=keys, seconds=seconds(TAP))),
        (
            "click",
            "Click at a place in the picture",
            _schema(["x", "y"], x=x, y=y, button=button, double={"type": "boolean"}, seconds=seconds(TAP)),
        ),
        ("move_mouse", "Move the mouse to a place, without a click", _schema(["x", "y"], x=x, y=y)),
        (
            "look",
            "Push the mouse by a number of pixels. For games that turn the view with the mouse and hide its "
            "arrow",
            _schema(
                ["right", "down"],
                right={
                    "type": "integer",
                    "minimum": -1000,
                    "maximum": 1000,
                    "description": "Negative is left",
                },
                down={"type": "integer", "minimum": -1000, "maximum": 1000, "description": "Negative is up"},
                seconds=seconds(0.2, "How long the push takes"),
            ),
        ),
        (
            "drag",
            "Press a mouse button at a place, move to another one and let go",
            _schema(
                ["x", "y", "to_x", "to_y"],
                x=x,
                y=y,
                to_x=across("Where it ends"),
                to_y=along("Where it ends"),
                button=button,
                seconds=seconds(DRAG, "How long the movement takes"),
            ),
        ),
        (
            "scroll",
            "Turn the mouse wheel at a place",
            _schema(
                ["x", "y", "down"],
                x=x,
                y=y,
                down={
                    "type": "integer",
                    "minimum": -20,
                    "maximum": 20,
                    "description": "Notches. Negative is up",
                },
                right={
                    "type": "integer",
                    "minimum": -20,
                    "maximum": 20,
                    "description": "Notches. Negative is left",
                },
            ),
        ),
        (
            "type_text",
            "Type a text on the keyboard",
            _schema(["text"], text={"type": "string", "maxLength": 500}),
        ),
        (
            "gamepad",
            "Hold buttons and sticks of a gamepad, then let them go",
            _schema(
                [],
                buttons={"type": "array", "items": {"type": "string", "enum": list(BUTTONS)}},
                left={**stick, "description": "The left stick, [x, y]. Up is +1"},
                right={**stick, "description": "The right stick, [x, y]. Up is +1"},
                seconds=seconds(TAP),
            ),
        ),
        (
            "wait",
            "Let the game go on without touching anything",
            _schema(["seconds"], seconds={**seconds(1.0, "How long"), "maximum": LONGEST}),
        ),
        (
            "do",
            "Several steps without a break, for what one hand cannot do alone. To jump while running: "
            '[{"action": "hold", "keys": ["right"]}, {"action": "wait", "seconds": 0.5}, '
            '{"action": "press", "keys": ["space"], "seconds": 0.3}, {"action": "wait", "seconds": 0.5}]. '
            "Every other action works as a step, with its arguments beside `action`. `hold` and `release` "
            "exist only here. All keys are let go at the end",
            _schema(
                ["steps"],
                steps={
                    "type": "array",
                    "minItems": 1,
                    "maxItems": _MOST_STEPS,
                    "items": {
                        "type": "object",
                        "properties": {"action": {"type": "string", "enum": list(_IN_DO)}},
                        "required": ["action"],
                        "additionalProperties": True,
                    },
                },
            ),
        ),
    ]
    return [
        {"name": name, "description": about, "arguments": arguments}
        for name, about, arguments in actions
        if gamepad or name != "gamepad"
    ]
