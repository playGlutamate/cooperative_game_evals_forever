"""What a viewer hands in, and what we take of it. The same check for a model that we ask, and for a file.

A viewer sees pictures with the time printed on each. Every mark names one of these times. Code drops a mark
whose time was never shown: it points at nothing. Code cannot check that the words about a picture are true.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from playtester.agents.interface import JsonObject
from playtester.agents.session import wrong_arguments
from playtester.taste.judge import _share, _text

REVIEW_SCHEMA, PREFERENCE_SCHEMA = "playtester-film-review/1", "playtester-film-preference/1"

GOOD = ("smile", "laugh", "touched", "curious", "surprised")
BAD = ("confused", "bored", "put_off")
FEELINGS = (*GOOD, *BAD)
WOULD = ("watch_again", "like", "send_to_a_friend", "want_more")
CHOICES = ("first", "second", "neither")
OVERALL = "overall"
NEAR = 0.0051  # seconds. The stamps have two digits after the point
LONGEST_TEXT, LONGEST_STORY = 400, 800


@dataclass(frozen=True, slots=True)
class Mark:
    at: float  # seconds, one of the stamps that the viewer was shown
    feeling: str
    strength: float  # 0 to 1
    what: str  # what in the picture set it off


@dataclass(frozen=True, slots=True)
class Scored:
    criterion: str
    score: float | None  # None: the film does not try, or does not show it
    why: str
    at: tuple[float, ...]  # the stamps behind it


@dataclass(frozen=True, slots=True)
class View:
    """One viewer, once through one film."""

    viewer: str
    seen_by: str  # the model, or whoever wrote the file
    understood: str  # what happened, in the viewer's own words
    swiped_at: float | None  # None: stayed to the end
    swiped_why: str
    would: tuple[str, ...]
    marks: tuple[Mark, ...]
    scores: tuple[Scored, ...]
    dropped: int = 0  # marks that pointed at a time that was never shown


@dataclass(frozen=True, slots=True)
class Reason:
    film: str  # `first` or `second`, as shown
    at: float
    speaks: str  # `for` or `against` that film
    what: str


@dataclass(frozen=True, slots=True)
class Choice:
    """One viewer, once through two films, the one after the other."""

    viewer: str
    seen_by: str
    chosen: dict[str, str]  # `overall` and each criterion: first, second or neither
    why: str
    reasons: tuple[Reason, ...]
    dropped: int = 0


# The forms, as JSON Schema


def _list_of(items: JsonObject, description: str) -> JsonObject:
    return {"type": "array", "items": items, "description": description}


STAMP: JsonObject = {"type": "number", "description": "The time printed on the picture, copied exactly"}
MARK: JsonObject = {
    "type": "object",
    "properties": {
        "at": STAMP,
        "feeling": {"type": "string", "enum": list(FEELINGS)},
        "strength": _share("0.2 is a hint of it, 0.5 is plain, 0.9 is as strong as a short film gets"),
        "what": _text("What in this very picture set it off, in one plain sentence"),
    },
    "required": ["at", "feeling", "strength", "what"],
}
REASON: JsonObject = {
    "type": "object",
    "properties": {
        "film": {"type": "string", "enum": ["first", "second"]},
        "at": STAMP,
        "speaks": {"type": "string", "enum": ["for", "against"], "description": "For or against that film"},
        "what": _text("What in this very picture speaks for or against it, in one plain sentence"),
    },
    "required": ["film", "at", "speaks", "what"],
}


def _criterion(names: Sequence[str]) -> JsonObject:
    """Without names in a form that is seen before the film: they would say what to look for."""
    return {"type": "string", "enum": list(names)} if names else _text("Its name, as in the questions")


def _scored(names: Sequence[str]) -> JsonObject:
    return {
        "type": "object",
        "properties": {
            "criterion": _criterion(names),
            "shown": {"type": "boolean", "description": "Whether the film shows or tries anything of it"},
            "score": _share("0 is as poor as can be, 1 is the best you know. Leave it out if not `shown`"),
            "why": _text("One plain sentence that names what you saw"),
            "at": _list_of(STAMP, "The times behind it"),
        },
        "required": ["criterion", "shown", "why", "at"],
    }


GO_ON_FORM: JsonObject = {
    "type": "object",
    "properties": {
        "marks": _list_of(MARK, "What you felt at these pictures. An empty list is a good answer"),
        "swiped_at": {
            "type": "number",
            "description": "Only if you would have swiped away here: the time printed on the picture",
        },
        "swiped_why": _text("Only with `swiped_at`: why, in one plain sentence"),
    },
    "required": ["marks"],
}


# Said before the viewer knows by what the film is judged.
TELL_FORM: JsonObject = {
    "type": "object",
    "properties": {
        "understood": _text("What happened, in two or three sentences, as you would tell a friend"),
        "would": {
            "type": "array",
            "items": {"type": "string", "enum": list(WOULD)},
            "description": "What you would really do now. An empty list is the usual answer",
        },
    },
    "required": ["understood", "would"],
}


def scores_form(names: Sequence[str] = ()) -> JsonObject:
    return {
        "type": "object",
        "properties": {"scores": _list_of(_scored(names), "One for each criterion")},
        "required": ["scores"],
    }


def last_form(names: Sequence[str]) -> JsonObject:
    return joined(TELL_FORM, scores_form(names))


def joined(first: JsonObject, second: JsonObject) -> JsonObject:
    return {
        "type": "object",
        "properties": {**first["properties"], **second["properties"]},
        "required": [*first["required"], *second["required"]],
    }


def view_form(names: Sequence[str] = ()) -> JsonObject:
    """All of it in one, for a file."""
    first, last = GO_ON_FORM, last_form(names)
    return {
        "type": "object",
        "properties": {"seen_by": SEEN_BY, **first["properties"], **last["properties"]},
        "required": ["seen_by", *first["required"], *last["required"]],
    }


# Said before the viewer knows by what the films are judged.
OVERALL_FORM: JsonObject = {
    "type": "object",
    "properties": {
        "overall": {
            "type": "string",
            "enum": list(CHOICES),
            "description": "The film that you are more glad to have seen. `neither` is a full answer",
        },
        "why": _text("What decided it, in one or two plain sentences"),
        "reasons": _list_of(REASON, "What you saw that speaks for or against a film, two to six of them"),
    },
    "required": ["overall", "why", "reasons"],
}


def by_criterion_form(names: Sequence[str] = ()) -> JsonObject:
    asked = {
        "type": "object",
        "properties": {
            "criterion": _criterion(names),
            "choice": {"type": "string", "enum": list(CHOICES)},
        },
        "required": ["criterion", "choice"],
    }
    return {
        "type": "object",
        "properties": {
            "by_criterion": _list_of(asked, "Which film has more of it, one for each criterion"),
        },
        "required": ["by_criterion"],
    }


def choice_form(names: Sequence[str]) -> JsonObject:
    return joined(OVERALL_FORM, by_criterion_form(names))


SEEN_BY = _text(
    "Your model's name and a word for this session, the same in every file that this session writes"
)


def choice_file_form(names: Sequence[str] = ()) -> JsonObject:
    form = choice_form(names)
    return {
        **form,
        "properties": {"seen_by": SEEN_BY, **form["properties"]},
        "required": ["seen_by", *form["required"]],
    }


# The checks. ValueError says what is wrong, in words that a model can act on


def words(text: Any, longest: int = LONGEST_TEXT) -> str:
    return " ".join(str(text).split())[:longest]


def stamp_of(at: float, stamps: Sequence[float]) -> float | None:
    """The stamp that is meant, or None if there is no such picture."""
    near = min(stamps, key=lambda s: abs(s - at), default=None)
    return near if near is not None and abs(near - at) <= NEAR else None


def fits(form: JsonObject, given: Any, where: str) -> JsonObject:
    if not isinstance(given, dict):
        raise ValueError(f"{where} is not an object")
    said: JsonObject = {name: value for name, value in given.items() if value is not None}
    if problem := wrong_arguments(form, said):
        raise ValueError(f"in {where}, {problem}")
    if unknown := sorted(set(said) - set(form["properties"])):
        raise ValueError(f"{where} has no field `{unknown[0]}`")
    return said


def _each(given: Sequence[Any], form: JsonObject, what: str) -> list[JsonObject]:
    return [fits(form, one, f"{what} {n}") for n, one in enumerate(given)]


def marks_of(given: Sequence[Any], stamps: Sequence[float]) -> tuple[list[Mark], int]:
    """Those that point at a picture, in the order of the film, and how many did not."""
    kept: dict[tuple[float, str], Mark] = {}
    checked = _each(given, MARK, "mark")
    dropped = 0
    for one in checked:
        at, what = stamp_of(float(one["at"]), stamps), words(one["what"])
        if at is None or not what:
            dropped += 1
            continue
        kept.setdefault(
            (at, one["feeling"]), Mark(at, one["feeling"], round(float(one["strength"]), 2), what)
        )
    return sorted(kept.values(), key=lambda m: m.at), dropped


def swipe_of(given: JsonObject, stamps: Sequence[float]) -> tuple[float | None, str]:
    if given.get("swiped_at") is None:
        return None, ""
    at = stamp_of(float(given["swiped_at"]), stamps)
    if at is None:
        raise ValueError(
            f"`swiped_at` is {given['swiped_at']}, and no picture that you were shown has that time"
        )
    if not (why := words(given.get("swiped_why", ""))):
        raise ValueError("`swiped_at` needs `swiped_why`")
    return at, why


@dataclass(slots=True)
class Ending:
    """The last part of a view."""

    understood: str
    would: tuple[str, ...]
    scores: tuple[Scored, ...]


def ending_of(given: JsonObject, stamps: Sequence[float], names: Sequence[str]) -> Ending:
    understood = words(given["understood"], LONGEST_STORY)
    if not understood:
        raise ValueError("`understood` is empty")
    if wrong := [one for one in given["would"] if one not in WOULD]:
        raise ValueError(f"`would` cannot hold {wrong[0]!r}. It can hold {', '.join(WOULD)}")
    found: dict[str, Scored] = {}
    for one in _each(given["scores"], _scored(names), "score"):
        name = one["criterion"]
        if name in found:
            raise ValueError(f"there are two scores for {name}")
        if one["shown"] and one.get("score") is None:
            raise ValueError(f"{name} has no score")
        numbers = [at for at in one["at"] if isinstance(at, int | float) and not isinstance(at, bool)]
        at = tuple(sorted({s for a in numbers if (s := stamp_of(a, stamps)) is not None}))
        if one["shown"] and not at:
            raise ValueError(f"the score for {name} points at no picture that you were shown")
        score = round(float(one["score"]), 2) if one["shown"] else None
        found[name] = Scored(name, score, words(one["why"]), at)
    if missing := [name for name in names if name not in found]:
        raise ValueError(f"there is no score for {', '.join(missing)}")
    return Ending(understood, tuple(dict.fromkeys(given["would"])), tuple(found[name] for name in names))


def view_of(given: Any, viewer: str, stamps: Sequence[float], names: Sequence[str]) -> View:
    """A whole view from a file."""
    given = fits(view_form(names), given, "the answer")
    marks, dropped = marks_of(given["marks"], stamps)
    swiped_at, why = swipe_of(given, stamps)
    end = ending_of(given, stamps, names)
    return View(
        viewer, _reader(given), end.understood, swiped_at, why, end.would, tuple(marks), end.scores, dropped
    )


def choice_of(
    given: Any,
    viewer: str,
    stamps: tuple[Sequence[float], Sequence[float]],
    names: Sequence[str],
    seen_by: str = "",
) -> Choice:
    """`stamps` are those of the first film and of the second one, as this viewer saw them."""
    given = fits(choice_form(names) if seen_by else choice_file_form(names), given, "the answer")
    of = {"first": stamps[0], "second": stamps[1]}
    reasons, dropped = [], 0
    for one in _each(given["reasons"], REASON, "reason"):
        at, what = stamp_of(float(one["at"]), of[one["film"]]), words(one["what"])
        if at is None or not what:
            dropped += 1
        else:
            reasons.append(Reason(one["film"], at, one["speaks"], what))
    chosen = {OVERALL: given["overall"]}
    form = choice_form(names)["properties"]["by_criterion"]["items"]
    for one in _each(given["by_criterion"], form, "criterion"):
        if one["criterion"] in chosen:
            raise ValueError(f"there are two choices for {one['criterion']}")
        chosen[one["criterion"]] = one["choice"]
    if missing := [name for name in names if name not in chosen]:
        raise ValueError(f"there is no choice for {', '.join(missing)}")
    winner = given["overall"]
    if winner != "neither" and not any((r.film == winner) == (r.speaks == "for") for r in reasons):
        raise ValueError(f"no reason with a time that you were shown speaks for the {winner} film")
    return Choice(viewer, seen_by or _reader(given), chosen, words(given["why"]), tuple(reasons), dropped)


def _reader(given: JsonObject) -> str:
    if not (seen_by := words(given["seen_by"])):
        raise ValueError("`seen_by` is empty")
    return seen_by


@dataclass(frozen=True, slots=True)
class Shown:
    """A film as the viewers got it."""

    name: str
    sha256: str
    seconds: float
    stamps: tuple[float, ...] = field(repr=False, default=())


def as_json(thing: Any) -> JsonObject:
    return dataclasses.asdict(thing)
