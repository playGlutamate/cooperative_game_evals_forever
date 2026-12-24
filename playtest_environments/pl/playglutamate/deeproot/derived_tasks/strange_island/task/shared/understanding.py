"""What a bot may answer here: the same as in every Deeproot task, and what it puts into a craft as well."""

from __future__ import annotations

from answers import LARGEST_NUMBER, understood
from island import MOST_KINDS

from interfaces.serialization import JsonObject, JsonValue


def action_of(answer: JsonValue) -> JsonObject | None:
    """A small plain action, or None. `answers.py` leaves `use` out, so it is checked and added here."""
    action = understood(answer)
    if action is None or not isinstance(answer, dict):
        return None
    given = answer.get("args")
    use = given.get("use") if isinstance(given, dict) else None
    if use is None or action["name"] != "craft":
        return action
    if not isinstance(use, dict) or len(use) > MOST_KINDS:
        return None
    # Names are checked by the rule for texts, as if each were an item.
    if any(understood({"name": "craft", "args": {"item": name}}) is None for name in use):
        return None
    if any(type(n) is not int or not 0 < n <= LARGEST_NUMBER for n in use.values()):
        return None
    args = action["args"]
    assert isinstance(args, dict)
    return {"name": "craft", "args": args | {"use": dict(use)}}
