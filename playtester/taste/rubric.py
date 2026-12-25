"""A game's own criteria for the judge, from a TOML file in the game's repository.

against = "A calm game for ten minutes in the evening."
ours = true                       # the eight of criteria.py too. Without it, only those of this file

[[criterion]]
name = "readable"
title = "Easy to read"
look_for = "High: every text can be read at a glance. Low: it is cut off, or lies on other things."
group = "looks"                                                 # if you want to sort them later
anchors = [{ score = 0.3, means = "One text is cut off", example = "The sign says: To the harb" }]
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from playtester.agents.interface import UsageError
from playtester.taste.criteria import OURS, Anchor, Criterion, Rubric

NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
FILE = {"against": str, "ours": bool, "criterion": list}
ONE = {"name": str, "title": str, "look_for": str, "group": str, "anchors": list}
ANCHOR = {"score": (int, float), "means": str, "example": str}
WORDS = {str: "a text in quotes", bool: "true or false", list: "a list", (int, float): "a number"}


def load_rubric(path: Path | None, usual: Rubric = OURS) -> Rubric:
    """`usual` if there is no file: the eight for games. A film is judged by others."""
    if path is None:
        return usual
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise UsageError(f"the criteria in {path} cannot be read: {error}") from None
    try:
        return _rubric(document, usual)
    except ValueError as error:
        raise UsageError(f"{path}: {error}", "docs/is-it-fun.md shows how to write such a file") from None


def _rubric(document: Mapping[str, Any], usual: Rubric) -> Rubric:
    _check(document, FILE, "the file", needs=("criterion",))
    own = tuple(_criterion(one, number) for number, one in enumerate(document["criterion"], 1))
    criteria = (*(usual.criteria if document.get("ours") else ()), *own)
    names = [c.name for c in criteria]
    if twice := sorted({name for name in names if names.count(name) > 1}):
        raise ValueError(f"there are two criteria called {', '.join(twice)}")
    return Rubric(criteria, document.get("against", "").strip())


def _criterion(given: Any, number: int) -> Criterion:
    where = f"criterion {number}"
    _check(given, ONE, where, needs=("name", "look_for"))
    name = given["name"]
    if not NAME.fullmatch(name):
        raise ValueError(f"{where}: `name` must be small letters, digits and _, but is {name!r}")
    title = given.get("title") or name.replace("_", " ").capitalize()
    anchors = sorted(
        (_anchor(a, f"{where}, {name}") for a in given.get("anchors", ())), key=lambda a: a.score
    )
    return Criterion(name, title, "", given["look_for"].strip(), given.get("group", ""), tuple(anchors))


def _anchor(given: Any, where: str) -> Anchor:
    _check(given, ANCHOR, f"an anchor of {where}", needs=("score", "means"))
    if not 0 <= given["score"] <= 1:
        raise ValueError(f"an anchor of {where}: `score` must be from 0 to 1, but is {given['score']}")
    return Anchor(float(given["score"]), given["means"].strip(), given.get("example", "").strip())


def _check(given: Any, known: Mapping[str, Any], where: str, needs: tuple[str, ...]) -> None:
    if not isinstance(given, dict):
        raise ValueError(f"{where} must have names and values, but is {given!r}")
    for key, value in given.items():
        if key not in known:
            raise ValueError(f"{where} has no setting `{key}`. There are: {', '.join(known)}")
        if not isinstance(value, known[key]) or (isinstance(value, bool) and known[key] is not bool):
            raise ValueError(f"{where}: `{key}` must be {WORDS[known[key]]}, but is {value!r}")
    for key in needs:
        value = given.get(key)
        if value is None or value == [] or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"{where} needs `{key}`")
