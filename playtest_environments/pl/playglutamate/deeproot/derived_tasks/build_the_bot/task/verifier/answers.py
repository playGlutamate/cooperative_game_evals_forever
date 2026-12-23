"""The one rule for what a submitted bot may answer: a plain, small action. Everything else becomes `wait`.

It is applied before the engine or the replay sees an answer, so that no answer can end the grading.
All tasks that run bots have this same file.
"""

from __future__ import annotations

from interfaces.serialization import JsonObject, JsonValue

LONGEST_TEXT = 100
LARGEST_NUMBER = 1_000_000
# The arguments that the engine reads. Any other is left out, as the engine would ignore it anyway.
ARGUMENTS = ("dir", "at", "block", "item", "id", "say")


def _text(value: JsonValue) -> bool:
    """Short, and without the halves of characters that no file can hold."""
    return isinstance(value, str) and len(value) <= LONGEST_TEXT and _encodes(value)


def _encodes(value: str) -> bool:
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _number(value: JsonValue) -> bool:
    return type(value) is int and abs(value) <= LARGEST_NUMBER


def _plain(value: JsonValue) -> bool:
    if isinstance(value, list):
        return len(value) == 3 and all(_number(one) for one in value)
    return _text(value) or _number(value)


def understood(answer: JsonValue) -> JsonObject | None:
    """The action in its own small copy, or None if it is not one."""
    if not isinstance(answer, dict) or not _text(answer.get("name")):
        return None
    given = answer.get("args")
    if given is None:
        given = {}
    if not isinstance(given, dict):
        return None
    args = {name: given[name] for name in ARGUMENTS if given.get(name) is not None}
    if not all(_plain(value) for value in args.values()):
        return None
    return {"name": answer["name"], "args": args}
