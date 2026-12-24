"""Writes report.json, report.md and report.html beside the record of a run."""

from __future__ import annotations

import base64
import json
from importlib.resources import files
from pathlib import Path

from playtester.agents.interface import JsonObject, Picture
from playtester.agents.pictures import for_report
from playtester.agents.record import RUNS
from playtester.agents.scripted import lines_of
from playtester.history import bring_up_to_date
from playtester.report.build import Report, build
from playtester.report.compare import changes, comparable, since
from playtester.report.markdown import markdown, peaks, who_played
from playtester.report.taste import NOT_A_MEASURE, add_taste, titles
from playtester.taste.contract import REFLECTION

MOST_BYTES = 18_000_000  # of pictures in one page, so that it can still be mailed
SIZES = (960, 640, 400)
SHOWN = ("step", "note", "said", "crash", "hang", "limit", "review", "malformed", "thinking", REFLECTION)


def _earlier(folder: Path, data: JsonObject) -> JsonObject | None:
    """The last run before this one that it can be compared with."""
    for other in sorted(folder.parent.glob("*/report.json"), reverse=True):
        if other.parent.name >= folder.name or folder.parent.name != RUNS.name:
            continue
        try:
            found: JsonObject = json.loads(other.read_text(encoding="utf-8"))
            if found["schema"] == data["schema"] and comparable(found, data):
                since(found, data)  # whether an older report has all that is needed
                return found
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def write_report(folder: Path) -> Report:
    data = build(folder)
    add_taste(folder, data, list(lines_of(folder)))
    before = _earlier(folder, data)
    data["since_last"] = since(before, data) if before else None
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    (folder / "report.json").write_text(text, encoding="utf-8", newline="\n")
    (folder / "report.md").write_text(markdown(data), encoding="utf-8", newline="\n")
    (folder / "report.html").write_text(page(folder, data), encoding="utf-8", newline="\n")
    bring_up_to_date(folder, data)
    return Report(folder, data)


def _inside(value: object) -> str:
    """JSON that cannot end the script element that holds it."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _small(path: Path, longest: int) -> Picture | None:
    try:
        return for_report(path.read_bytes(), longest)
    except OSError:
        return None


def pictures(folder: Path, frames: list[str], important: set[str]) -> dict[str, str]:
    """The pictures as they go into the page: smaller if there are many, and the important ones first."""
    frames = sorted(dict.fromkeys(frames), key=lambda f: f not in important)
    small: dict[str, Picture] = {}
    for longest in SIZES:
        small = {}
        for frame in frames:
            if (found := _small(folder / frame, longest)) is not None:
                small[frame] = found
        if sum(len(p.data) for p in small.values()) <= MOST_BYTES:
            break
    result, used = {}, 0
    for frame, picture in small.items():
        used += len(picture.data)
        if used > MOST_BYTES:
            break
        result[frame] = f"data:{picture.media_type};base64,{base64.b64encode(picture.data).decode()}"
    return result


def page(folder: Path, data: JsonObject) -> str:
    lines = [line for line in lines_of(folder) if line["type"] in SHOWN and line.get("player")]
    frames = [line["frame"] for line in lines if line.get("frame")]
    important = {m["frame"] for f in data["findings"] for m in f["moments"] if m["frame"]}
    important |= {m["frame"] for m in data.get("taste", {}).get("moments", ()) if m["frame"]}
    template = files("playtester.report").joinpath("page.html").read_text(encoding="utf-8")
    best = {p["id"]: [[title, scale, f] for title, scale, f in peaks(data, p["id"])] for p in data["players"]}
    whole = {"report": data, "lines": lines, "about": who_played(data), "peaks": best}
    if "taste" in data:
        whole |= {"not_a_measure": NOT_A_MEASURE, "titles": titles()}
    whole["changes"] = changes(data["since_last"]) if data["since_last"] else []
    return template.replace("/*DATA*/null", _inside(whole)).replace(
        "/*PICTURES*/null", _inside(pictures(folder, frames, important))
    )
