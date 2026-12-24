"""Reads the protocol's messages, and says in plain words what is wrong with one.

`playtester conformance` and a real playtest use the same rules, so a game that passes one cannot fail the
other here.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Callable, Mapping
from typing import Any, TypeGuard

from playtester.game import Action, GameInfo, Observation, Status

PROTOCOL = "playtester/1"
MAX_MESSAGE = 64 * 1024 * 1024
NO_ARGUMENTS: Mapping[str, Any] = {"type": "object", "properties": {}}

_ACTION_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
_STATUSES = ", ".join(f'"{status}"' for status in Status)
_PICTURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")


def is_text(value: object) -> bool:
    return isinstance(value, str)


def is_number(value: object) -> TypeGuard[float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


def is_whole(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and value == int(value)


def _is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_object(value: object) -> bool:
    return isinstance(value, dict)


def _is_bool(value: object) -> bool:
    return isinstance(value, bool)


def _short(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 80 else text[:77] + "..."


def _wrong_types(
    message: Mapping[str, Any], fields: Mapping[str, tuple[Callable[[object], bool], str]]
) -> list[str]:
    # null counts as left out: several engines write every field of a class
    return [
        f'"{name}" must be {what}, but is {_short(message[name])}'
        for name, (check, what) in fields.items()
        if message.get(name) is not None and not check(message[name])
    ]


def action_faults(action: object) -> list[str]:
    if not isinstance(action, dict):
        return [f'each action must be an object with "name" and "description", but one is {_short(action)}']
    name = action.get("name")
    if not isinstance(name, str) or not _ACTION_NAME.fullmatch(name):
        return [f'an action\'s "name" must have 1 to 64 letters, digits, _ or -, but one is {_short(name)}']
    faults = _wrong_types(action, {"description": (is_text, "a text")})
    schema = action.get("arguments")
    if schema is None:
        return faults
    if not isinstance(schema, dict) or schema.get("type") != "object":
        return [*faults, f'"arguments" of {name} must be a JSON Schema with "type": "object"']
    properties = schema.get("properties", {})
    if not isinstance(properties, dict) or not all(isinstance(one, dict) for one in properties.values()):
        return [*faults, f'"properties" of {name} must be an object that holds one schema for each argument']
    required = schema.get("required", [])
    if not _is_texts(required):
        return [*faults, f'"required" of {name} must be a list of argument names']
    missing = [one for one in required if one not in properties]
    if missing:
        faults.append(f'{name} requires "{missing[0]}", but does not describe it in "properties"')
    return faults


def hello_faults(hello: Mapping[str, Any]) -> list[str]:
    """Everything that is wrong with a hello, except its token."""
    if hello.get("op") != "hello":
        return [f'the first message must have "op": "hello", but it is {_short(hello)}']
    faults = []
    protocol = hello.get("protocol")
    if protocol != PROTOCOL:
        faults.append(f'"protocol" must be "{PROTOCOL}", but is {_short(protocol)}')
    if not isinstance(hello.get("game"), str) or not hello["game"].strip():
        faults.append('"game" must be the name of the game')
    faults += _wrong_types(
        hello,
        {
            "version": (is_text, "a text"),
            "engine": (is_text, "a text"),
            "about": (is_text, "a text"),
            "can": (_is_texts, "a list of texts"),
            "players": (_is_texts, "a list of names"),
            "real_time": (_is_bool, "true or false"),
        },
    )
    actions = hello.get("actions")
    if not isinstance(actions, list) or not actions:
        return [*faults, '"actions" must be a list with at least one action']
    for action in actions:
        faults += action_faults(action)
    names = [action["name"] for action in actions if isinstance(action, dict) and is_text(action.get("name"))]
    faults += [f'two actions have the name "{name}"' for name in sorted(set(names)) if names.count(name) > 1]
    return faults


def picture_fault(name: str, value: object) -> str | None:
    if not isinstance(value, str):
        return f'"{name}" must be a picture in base64, but is {_short(value)}'
    if value.startswith("data:"):
        return f'"{name}" must be base64 alone, without "data:image/png;base64," before it'
    try:
        start = base64.b64decode(value, validate=True)[:8]
    except (binascii.Error, ValueError):
        return f'"{name}" is not valid base64, which has no spaces or line breaks'
    if not start.startswith(_PICTURES):
        return f'"{name}" is neither a PNG nor a JPEG'
    return None


def answer_faults(answer: Mapping[str, Any], known: Mapping[str, Action]) -> list[str]:
    """Everything that is wrong with an answer to reset, act or observe."""
    ok = answer.get("ok")
    if not isinstance(ok, bool):
        return [f'"ok" must be true or false, but is {_short(ok)}']
    if not ok:
        error = answer.get("error")
        if isinstance(error, str) and error.strip():
            return []
        return ['an answer with "ok": false must say why in "error"']
    faults = []
    status = answer.get("status")
    if status not in list(Status):
        faults.append(f'"status" must be one of {_STATUSES}, but is {_short(status)}')
    faults += _wrong_types(
        answer,
        {
            "text": (is_text, "a text"),
            "events": (_is_texts, "a list of texts"),
            "problems": (_is_texts, "a list of texts"),
            "state": (_is_object, "an object"),
            "time": (is_number, "a number of seconds"),
            "turn": (_is_texts, "a list of players"),
            "actions": (lambda value: isinstance(value, list), "a list"),
            "frames": (lambda value: isinstance(value, list), "a list of pictures"),
        },
    )
    if faults:
        return faults
    pictures = [("frames", frame) for frame in answer.get("frames") or []]
    if answer.get("screenshot") is not None:
        pictures.append(("screenshot", answer["screenshot"]))
    faults += [fault for name, value in pictures if (fault := picture_fault(name, value))]
    for action in answer.get("actions") or []:
        if not isinstance(action, str):
            faults += action_faults(action)
        elif action not in known:
            faults.append(f'"actions" names "{action}", which the game has never described')
    return faults


def read_action(action: Mapping[str, Any]) -> Action:
    return Action(action["name"], action.get("description") or "", action.get("arguments") or NO_ARGUMENTS)


def read_hello(hello: Mapping[str, Any]) -> GameInfo:
    """Only for a hello without faults."""
    return GameInfo(
        name=hello["game"].strip(),
        actions=tuple(read_action(action) for action in hello["actions"]),
        version=hello.get("version") or "",
        engine=hello.get("engine") or "",
        about=hello.get("about") or "",
        can=frozenset(hello.get("can") or ()),
        players=tuple(hello.get("players") or ()),
        real_time=bool(hello.get("real_time")),
    )


def read_answer(answer: Mapping[str, Any], known: Mapping[str, Action], last_status: Status) -> Observation:
    """Only for an answer without faults."""
    if not answer["ok"]:
        return Observation(
            status=last_status,
            ok=False,
            error=answer["error"].strip(),
            problems=tuple(answer.get("problems") or ()) if _is_texts(answer.get("problems")) else (),
        )
    actions, turn, shot, time = (answer.get(name) for name in ("actions", "turn", "screenshot", "time"))
    return Observation(
        status=Status(answer["status"]),
        text=answer.get("text") or "",
        events=tuple(answer.get("events") or ()),
        screenshot=base64.b64decode(shot) if shot is not None else None,
        frames=tuple(base64.b64decode(frame) for frame in answer.get("frames") or ()),
        state=answer.get("state"),
        problems=tuple(answer.get("problems") or ()),
        time=float(time) if time is not None else None,
        turn=tuple(turn) if turn is not None else None,
        actions=None
        if actions is None
        else tuple(known[action] if isinstance(action, str) else read_action(action) for action in actions),
    )


_TYPES: Mapping[str, tuple[Callable[[object], bool], str]] = {
    "string": (is_text, "a text"),
    "number": (is_number, "a number"),
    "integer": (is_whole, "a whole number"),
    "boolean": (_is_bool, "true or false"),
    "array": (lambda value: isinstance(value, list), "a list"),
    "object": (_is_object, "an object"),
}


def argument_fault(schema: Mapping[str, Any], value: object, name: str = "") -> str | None:
    """Why this value does not fit the schema, for a player. Knows the parts of JSON Schema that games use."""
    kind = schema.get("type")
    if isinstance(kind, str) and kind in _TYPES and not _TYPES[kind][0](value):
        return f'"{name}" must be {_TYPES[kind][1]}, but is {_short(value)}.'
    choices = schema.get("enum")
    if isinstance(choices, list) and value not in choices:
        return f'"{name}" must be one of {", ".join(map(_short, choices))}, but is {_short(value)}.'
    if is_number(value):
        low, high = schema.get("minimum"), schema.get("maximum")
        if is_number(low) and value < low:
            return f'"{name}" must be at least {low}, but is {_short(value)}.'
        if is_number(high) and value > high:
            return f'"{name}" must be at most {high}, but is {_short(value)}.'
    if isinstance(value, list):
        fewest, most = schema.get("minItems"), schema.get("maxItems")
        if (is_number(fewest) and len(value) < fewest) or (is_number(most) and len(value) > most):
            return f'"{name}" has {len(value)} entries, and that is too few or too many.'
        items = schema.get("items")
        if isinstance(items, dict):
            for item in value:
                if fault := argument_fault(items, item, name):
                    return fault
    if isinstance(value, dict):
        return _object_fault(schema, value)
    return None


def _object_fault(schema: Mapping[str, Any], value: Mapping[str, Any]) -> str | None:
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return None
    for name in schema.get("required") or ():
        if name not in value:
            return f'"{name}" is missing.'
    for name, one in value.items():
        if name in properties:
            if fault := argument_fault(properties[name], one, name):
                return fault
        elif not schema.get("additionalProperties"):
            real = ", ".join(properties) or "none"
            return f'There is no argument "{name}". The arguments are: {real}.'
    return None
