"""What `judge` and `improve` left beside the record of a run, as a part of the report.

A run that nobody judged has none of this, and its report is the same as it was before there was a judge.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from playtester.agents.interface import JsonObject
from playtester.errors import PlaytesterError
from playtester.report.build import count
from playtester.taste.contract import (
    IMPROVEMENTS_FILE,
    IMPROVEMENTS_SCHEMA,
    TASTE_FILE,
    TASTE_SCHEMA,
)
from playtester.taste.criteria import CRITERIA
from playtester.taste.emotions import TONES

NOT_A_MEASURE = "What a model says about itself is not a measure of fun."
MOST_MOMENTS = 8  # in report.md
MOMENT = ("player", "action", "emotion", "strength", "quote", "cause")
VERDICT = ("criterion", "score", "why", "moments")
OBSERVED = ("picture", "criterion", "what", "where")
SHOT = ("player", "action", "frame")
IMPROVEMENT = ("title", "problem", "change", "files", "moments", "helps", "effort", "check")

EVIDENCE = ("run", "player", "action", "emotion", "quote")


def _read(path: Path, schema: str) -> JsonObject | None:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise PlaytesterError(f"{path} cannot be read: {error}") from error
    if not isinstance(found, dict) or found.get("schema") != schema:
        raise PlaytesterError(f"{path} is not in the shape {schema}. Make it again.")
    return found


def _picture(moment: JsonObject, lines: Iterable[JsonObject]) -> str | None:
    """The picture of this moment, or the last one that its player had seen. Only pictures of this run."""
    seen, last = set(), None
    for line in lines:
        if line["type"] != "step" or line["player"] != moment["player"] or not line.get("frame"):
            continue
        seen.add(line["frame"])
        if line["step"] <= moment["action"]:
            last = line["frame"]
    return moment.get("frame") if moment.get("frame") in seen else last


def _places(numbers: Iterable[int], moments: list[JsonObject]) -> list[int]:
    return [n for n in numbers if 0 <= n < len(moments)]


def _seen(found: JsonObject, shots: list[JsonObject]) -> JsonObject:
    seen = [{name: o[name] for name in OBSERVED} for o in found["observations"]]
    return {
        "pictures": shots,
        "pictures_taken": found["pictures_taken"],
        "observations": [o for o in seen if _places([o["picture"]], shots)],
    }


def add_taste(folder: Path, data: JsonObject, lines: list[JsonObject]) -> None:
    """Puts `taste` and `improvements` into the report's data, if the run has them."""
    found = _read(folder / TASTE_FILE, TASTE_SCHEMA)
    if found is None:
        return
    path = folder / TASTE_FILE
    try:
        moments = [
            {**{name: m[name] for name in MOMENT}, "tone": TONES[m["emotion"]], "frame": _picture(m, lines)}
            for m in found["moments"]
        ]
        shots = [{name: s[name] for name in SHOT} for s in found.get("pictures", ())]
        called = {c["name"]: c["title"] for c in found.get("criteria", ())}
        data["taste"] = {
            "judge": found["judge_model"],
            "answered_by": found.get("answered_by", []),
            "summary": found["summary"],
            "moments": moments,
            "verdicts": [
                {**{name: v[name] for name in VERDICT}, "moments": _places(v["moments"], moments),
                 **({"pictures": _places(v.get("pictures", ()), shots)} if shots else {})}
                for v in found["verdicts"]
            ],
            "dropped": found["dropped"],
            **(_seen(found, shots) if shots else {}),
            **({"titles": called} if called else {}),
        }  # fmt: skip
        improved = _read(folder / IMPROVEMENTS_FILE, IMPROVEMENTS_SCHEMA)
        if improved is not None:
            path = folder / IMPROVEMENTS_FILE
            data["improvements"] = [
                {
                    **{name: i[name] for name in IMPROVEMENT},
                    "moments": _places(i["moments"], moments),
                    "evidence": [{name: e[name] for name in EVIDENCE} for e in i.get("evidence", ())],
                }
                for i in improved["improvements"]
            ]
    except (KeyError, TypeError) as error:
        raise PlaytesterError(f"{path} lacks something: {error!r}. Make it again.") from error


def titles() -> dict[str, str]:
    return {c.name: c.title for c in CRITERIA}


def named(name: str) -> str:
    return name.replace("_", " ")


def how_many(moments: list[JsonObject]) -> str:
    """`3 curiosity, 2 frustration`, the most frequent first."""
    return ", ".join(f"{n} {named(e)}" for e, n in Counter(m["emotion"] for m in moments).most_common())


def _strongest(moments: list[JsonObject]) -> list[JsonObject]:
    best = sorted(moments, key=lambda m: -m["strength"])[:MOST_MOMENTS]
    return [m for m in moments if m in best]


def _at(numbers: list[int], taste: JsonObject, pictures: Iterable[int] = ()) -> str:
    actions = [taste["moments"][n]["action"] for n in numbers]
    actions += [taste["pictures"][n]["action"] for n in pictures]
    return ", ".join(map(str, sorted(set(actions)) if pictures else dict.fromkeys(actions)))


def taste_lines(data: JsonObject) -> list[str]:
    """The short form for report.md."""
    from playtester.report.markdown import safe

    taste = data.get("taste")
    if taste is None:
        return []
    called = titles() | taste.get("titles", {})
    moments = taste["moments"]
    out = ["### Was it fun?", "", safe(taste["summary"]), ""]
    by = f"Read from the session by {safe(taste['judge'])}. The quotes are the player's own words"
    if taste.get("pictures"):
        saw = f"{len(taste['pictures'])} of {count(taste['pictures_taken'], 'picture')}"
        by = by.replace(". The", f", which also saw {saw}. The", 1)
    out += [f"{by}, the feelings are the judge's reading. {NOT_A_MEASURE}", ""]
    if moments:
        out += [f"{count(len(moments), 'moment')}: {safe(how_many(moments))}.", ""]
    shown = _strongest(moments)
    if len(shown) < len(moments):
        out += [f"The {len(shown)} strongest:", ""]
    many = len({m["player"] for m in moments}) > 1
    for m in shown:
        whose = f", {m['player']}" if many else ""
        where = f"action {m['action']}{whose}, strength {m['strength']:.1f}"
        out.append(f"- **{safe(named(m['emotion']))}** ({where}): “{safe(m['quote'])}” {safe(m['cause'])}")
    if taste["dropped"]:
        out += ["", f"{count(taste['dropped'], 'moment')} left out: the quote was not in the record."]
    if taste["verdicts"]:
        out += ["", "| What we look at | 0 to 1 | Why | At action |", "|---|---|---|---|"]
        for v in taste["verdicts"]:
            title = called.get(v["criterion"], named(v["criterion"]))
            score = "not shown" if v["score"] is None else f"{v['score']:.1f}"
            at = _at(v["moments"], taste, v.get("pictures", ()))
            out.append(f"| {safe(title)} | {score} | {safe(v['why'])} | {at} |")
    if taste.get("observations"):
        out += ["", "What the judge saw in the pictures itself:", ""]
        for o in taste["observations"]:
            at = taste["pictures"][o["picture"]]["action"]
            title = called.get(o["criterion"], named(o["criterion"]))
            out.append(f"- **{safe(title)}** (action {at}, {safe(o['where'])}): {safe(o['what'])}")
    if data.get("improvements"):
        out += ["", "### What to change, most useful first", ""]
        for number, i in enumerate(data["improvements"], 1):
            about = f"{i['effort']}, helps {' and '.join(i['helps'])}"
            out.append(f"{number}. **{safe(i['title'])}** ({safe(about)}). {safe(i['change'])}")
            facts = [f"In {', '.join(map(safe, i['files']))}"] if i["files"] else []
            facts += [f"because of action {_at(i['moments'], taste)}"] if i["moments"] else []
            if facts:
                out.append(f"   <sub>{'; '.join(facts)}</sub>")
    return [*out, ""]
