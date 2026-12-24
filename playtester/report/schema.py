"""The shape of report.json, as a JSON Schema. `playtester report --schema` prints it.

New fields can appear at any time. What is here keeps its name and meaning in `playtester-report/1`.
"""

from __future__ import annotations

from playtester.agents.interface import JsonObject
from playtester.agents.session import ENDINGS, FEELINGS
from playtester.report.build import SCHEMA

TEXT: JsonObject = {"type": "string"}
COUNT: JsonObject = {"type": "integer", "minimum": 0}
MAYBE_TEXT: JsonObject = {"type": ["string", "null"]}
MAYBE_NUMBER: JsonObject = {"type": ["number", "null"], "description": "null if it is not known"}


def _object(required: JsonObject, optional: JsonObject | None = None, about: str = "") -> JsonObject:
    made: JsonObject = {
        "type": "object",
        "properties": {**required, **(optional or {})},
        "required": list(required),
    }
    return {**made, "description": about} if about else made


def _list(of: JsonObject, about: str = "") -> JsonObject:
    return {"type": "array", "items": of, **({"description": about} if about else {})}


MEASURED = ("crash", "hang", "no_start", "problem", "no_effect", "stuck")
SAID = ("bug", "confusing", "fun", "idea")
MOMENT = _object(
    {"player": TEXT, "step": COUNT, "frame": MAYBE_TEXT},
    about="When something was: after which action of which player, and the last picture until then",
)
ACTION = _object({"name": TEXT, "arguments": {"type": "object"}})
FINDING = _object(
    {
        "id": TEXT,
        "kind": {"enum": [*MEASURED, *SAID]},
        "basis": {
            "enum": ["measured", "said"],
            "description": "measured: the program saw it happen. said: a player's opinion, perhaps wrong",
        },
        "title": TEXT,
        "detail": TEXT,
        "players": _list(TEXT, "Everybody who saw or said it"),
        "moments": _list(MOMENT),
    },
    {
        "quotes": _list(_object({"player": TEXT, "step": COUNT, "kind": TEXT, "about": TEXT, "text": TEXT})),
        "times": COUNT,
        "log": TEXT,
        "steps": _list(ACTION, "The actions that lead to a crash, from the start of the game"),
        "again": {
            "description": "What happened when the same actions were repeated. null: not tried",
            "anyOf": [
                {"type": "null"},
                _object(
                    {
                        "tries": COUNT,
                        "happened": COUNT,
                        "shortened": {"type": "boolean"},
                        "file": TEXT,
                        "seed": {"type": ["integer", "null"]},
                    }
                ),
            ],
        },
    },
)
FELT: JsonObject = {
    "type": "object",
    "additionalProperties": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
    "description": "The mean of each scale, from 0 (none at all) to 1 (as much as can be)",
}
FEELING = {
    **_object(
        {
            "player": TEXT,
            "action": {**COUNT, "description": "How many actions it had done"},
            "time": {"type": "number", "description": "Seconds since its session began"},
            "note": {**TEXT, "description": "Why, in its own words. Can be empty"},
            **{name: {"type": "number", "minimum": 0, "maximum": 1} for name in FEELINGS},
        },
        about="What a player said it felt at one moment. The maker's own scales are further numbers",
    ),
    "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1},
}
PLAYER = _object(
    {
        "id": TEXT,
        "persona": TEXT,
        "title": TEXT,
        "agent": TEXT,
        "kind": {"enum": ["model", "outside", "random", "script"]},
        "ended": {**TEXT, "description": "Why the session ended"},
        "problem": {**MAYBE_TEXT, "description": "What stopped the player itself, such as a lost login"},
        "outcomes": _list(_object({"status": {"enum": ["won", "lost", "over"]}, "step": COUNT})),
        "claims_a_win": {"type": "boolean", "description": "It says it won, and the game never said so"},
        "actions": COUNT,
        "refused": COUNT,
        "restarts": COUNT,
        "places": {**COUNT, "description": "How many different views of the game it saw"},
        "longest_quiet": _object({"actions": COUNT, "from": COUNT, "to": COUNT}),
        "seconds": {"type": "number"},
        "input_tokens": COUNT,
        "output_tokens": COUNT,
        "cost": MAYBE_NUMBER,
        "felt": FELT,
        "feelings_missed": {**COUNT, "description": "How often it was asked and gave no usable answer"},
        "review": _object(
            {},
            {
                "ending": {"enum": list(ENDINGS)},
                "summary": TEXT,
                "fun": TEXT,
                "confusing": TEXT,
                "goal": TEXT,
                "rules": TEXT,
                "answer": TEXT,
                "change_first": TEXT,
                "play_again": {"type": "integer", "minimum": 1, "maximum": 5},
            },
            "The player's own words. Empty if it wrote no review",
        ),
    }
)
SHORT = _list(_object({"kind": TEXT, "basis": TEXT, "title": TEXT}))
SINCE = _object(
    {
        "run": TEXT,
        "numbers": _object({"before": {"type": "object"}, "after": {"type": "object"}}),
        "gone": SHORT,
        "still": SHORT,
        "new": SHORT,
        "warnings": _list(TEXT, "What else was different, and could be the reason"),
    }
)
REPORT: JsonObject = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Report of a playtest",
    **_object(
        {
            "schema": {"const": SCHEMA},
            "run": TEXT,
            "began": {**TEXT, "description": "UTC"},
            "complete": {"type": "boolean", "description": "false if the run was cut off"},
            "headline": TEXT,
            "game": _object({"name": TEXT, "version": TEXT, "engine": TEXT, "about": TEXT}),
            "seed": {"type": ["integer", "null"]},
            "limits": {"type": "object"},
            "players_saw_state": {"type": "boolean"},
            "question": TEXT,
            "answers": _list(_object({"player": TEXT, "text": TEXT})),
            "mode": {"enum": ["single", "multi", "co-op"]},
            "replay": {
                "description": "All actions played again in a fresh game, if the rule asked for it, else "
                "null. `action` is the first that led to something else, 0 the start",
                "anyOf": [
                    {"type": "null"},
                    _object(
                        {
                            "result": {"enum": ["confirmed", "differs", "not checked"]},
                            "actions": COUNT,
                            "action": {"type": ["integer", "null"]},
                            "fields": _list(TEXT),
                            "why": TEXT,
                        }
                    ),
                ],
            },
            "scales": _list(TEXT, "The feelings that were asked for"),
            "feelings_when": {
                "enum": ["during", "after"],
                "description": "after: remembered once the play was over, which nothing had interrupted",
            },
            "feelings": _list(
                FEELING, "A model's words about itself, not a measurement. Players without one: none"
            ),
            "felt": FELT,
            "players": _list(PLAYER),
            "with_opinions": {**COUNT, "description": "How many of the players can have an opinion at all"},
            "findings": _list(FINDING, "The measured ones first, then what was said"),
            "cost": MAYBE_NUMBER,
            "since_last": {
                "description": "Compared with the last run of the same game by the same players. null: none",
                "anyOf": [{"type": "null"}, SINCE],
            },
        }
    ),
}
