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
ANSWERED_BY = _list(TEXT, "The models that did it, as their server names them. Empty: it did not say")
PLAYER = _object(
    {
        "id": TEXT,
        "persona": TEXT,
        "title": TEXT,
        "agent": {**TEXT, "description": "Who was asked to play"},
        "answered_by": ANSWERED_BY,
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
PLACES = _list(COUNT, "Places in the list of moments, from 0")
SHARE: JsonObject = {"type": "number", "minimum": 0, "maximum": 1}
TASTE = _object(
    {
        "judge": {**TEXT, "description": "The model that was asked to read the session"},
        "answered_by": ANSWERED_BY,
        "summary": TEXT,
        "moments": _list(
            _object(
                {
                    "player": TEXT,
                    "action": COUNT,
                    "emotion": TEXT,
                    "tone": {"enum": ["good", "bad", "mixed"]},
                    "strength": SHARE,
                    "quote": {**TEXT, "description": "The player's own words, from the transcript"},
                    "cause": {**TEXT, "description": "What in the game set it off, as the judge reads it"},
                    "frame": MAYBE_TEXT,
                }
            )
        ),
        "verdicts": _list(
            _object(
                {
                    "criterion": TEXT,
                    "score": {**MAYBE_NUMBER, "description": "0 to 1. null: this session does not show it"},
                    "why": TEXT,
                    "moments": PLACES,
                },
                {"pictures": _list(COUNT, "Places in the list of pictures, from 0")},
            )
        ),
        "dropped": {**COUNT, "description": "Moments left out, as their quote is not in the transcript"},
    },
    {
        "pictures": _list(
            _object({"player": TEXT, "action": COUNT, "frame": TEXT}), "What the judge has seen, if anything"
        ),
        "titles": {"type": "object", "description": "What the criteria are called, by their names"},
        "pictures_taken": {**COUNT, "description": "How many different pictures there were to choose from"},
        "observations": _list(
            _object({"picture": COUNT, "criterion": TEXT, "what": TEXT, "where": TEXT}),
            "What the judge saw in a picture itself, whether or not the player spoke of it",
        ),
    },
    about="What the judge read in the session. Only there once the run was judged. Not a measure of fun",
)
IMPROVEMENT = _object(
    {
        "title": TEXT,
        "problem": TEXT,
        "change": TEXT,
        "files": _list(TEXT),
        "moments": PLACES,
        "helps": _list(TEXT),
        "effort": TEXT,
        "check": {**TEXT, "description": "How the next playtest shows whether it worked"},
        "evidence": _list(
            _object({"run": TEXT, "player": TEXT, "action": COUNT, "emotion": TEXT, "quote": TEXT}),
            "The moments it rests on, also those of other runs that were read together",
        ),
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
            "goal": _object({"name": TEXT, "text": TEXT}, about="Empty: whatever the game asks for"),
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
        },
        {
            "taste": TASTE,
            "improvements": _list(IMPROVEMENT, "Only there once `improve` ran. Most useful first"),
        },
    ),
}
