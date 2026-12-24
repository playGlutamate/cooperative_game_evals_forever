"""Results that stay. One small file for each playtest, in a folder that you commit with your game.

    history/<playtest>/<run>.json

A run's own folder, with every picture, is large and git ignores it. This is what is left to compare with next
month. Each run has a file of its own, so two people who play at the same time never have a merge conflict.
If a run is judged later, its file is brought up to date.
"""

from __future__ import annotations

import dataclasses
import json
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.report.build import Report

SCHEMA = "playtester-kept/1"
MARK = "kept.json"  # in a run's folder: where its result was kept
ELSEWHERE = re.compile(
    r'File "(?:/|[A-Za-z]:\\)[^"]*[/\\]([^"/\\]+)"'
)  # in a traceback, such as Python's own files
LONGEST_DETAIL = 2000  # characters of a finding


@dataclass(frozen=True, slots=True, kw_only=True)
class Kept:
    """What is kept of one run."""

    name: str
    """Of the playtest, as in the plan."""
    run: str
    began: str  # UTC
    game: str
    mode: str
    agents: tuple[str, ...]
    answered_by: tuple[str, ...] = ()
    """The models that really played, as their server names them. Empty if it did not say."""
    seed: int | None
    commit: str
    """Of the game. It ends in `+` if there were changes that nobody had committed."""
    version: str = ""
    """Of the files that the playtest depends on: see playtester/changes.py. Empty if nobody knows."""
    labels: Mapping[str, str]
    """The maker's own words, such as a build or a level. Kept as they are."""
    container: str
    """The image that it ran in. Empty without a container."""
    whole: bool
    """Played to its end: nobody broke it off, and no player failed, such as by a lost login."""
    status: str
    numbers: Mapping[str, float | None]
    """Actions, refused ones and restarts, those of `playtester report OLD NEW`, and every scale
    that the players were asked for."""
    scores: Mapping[str, float | None]
    """What the judge said to each criterion, from 0 to 1. Empty until the run is judged."""
    judge: str
    findings: tuple[Mapping[str, str], ...]
    seconds: float
    cost: float | None

    def number(self, name: str) -> float | None:
        """A score of the judge, or else a number of the playtest."""
        return self.scores[name] if name in self.scores else self.numbers.get(name)


def commit_of(root: Path, history: Path) -> str:
    """Empty if the game is not in git. What was kept does not count as a change of the game."""

    def git(*words: str) -> str | None:
        try:
            done = subprocess.run(["git", "-C", str(root), *words], capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout.decode(errors="replace").strip() if done.returncode == 0 else None

    root, history = root.resolve(), history.resolve()
    found = git("rev-parse", "--short=12", "HEAD")
    if not found:
        return ""
    inside = history != root and history.is_relative_to(root)
    changed = git(
        "status", "--porcelain", "--", ".", *([f":(exclude){history.as_posix()}"] if inside else [])
    )
    return found + ("+" if changed else "")


def _without_paths(text: str, root: Path) -> str:
    """The file is there to be committed, so it says nothing about the machine."""
    for path, short in ((str(root.resolve()), "."), (str(Path.home()), "~")):
        text = text.replace(path, short) if len(path) > 1 else text
    return ELSEWHERE.sub(r'File "\1"', text)


def _kept(data: Mapping[str, Any], about: Mapping[str, Any], root: Path) -> Kept:
    from playtester.report.build import Report
    from playtester.report.compare import numbers

    taste = data.get("taste") or {}
    return Kept(
        name=about["name"],
        run=data["run"],
        began=data["began"],
        game=data["game"]["name"],
        mode=data["mode"],
        agents=tuple(about["agents"]),
        answered_by=tuple(dict.fromkeys(m for p in data["players"] for m in p.get("answered_by", ()))),
        seed=data["seed"],
        commit=about["commit"],
        version=about["version"],
        labels=about["labels"],
        container=about["container"],
        whole=data["complete"] and not any(p["problem"] for p in data["players"]),
        status=Report(Path(), dict(data)).status,
        numbers={
            **numbers(dict(data)),
            **{each: sum(p[each] for p in data["players"]) for each in ("actions", "refused", "restarts")},
            **data["felt"],
        },
        scores={v["criterion"]: v["score"] for v in taste.get("verdicts", ())},
        judge=taste.get("judge", ""),
        findings=tuple(
            {
                "kind": f["kind"],
                "basis": f["basis"],
                "title": _without_paths(f["title"], root),
                "detail": _without_paths(f["detail"], root)[:LONGEST_DETAIL],
            }
            for f in data["findings"]
        ),
        seconds=about["seconds"],
        cost=data["cost"],
    )


def _write(path: Path, value: Mapping[str, Any]) -> None:
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def keep(
    report: Report,
    history: Path,
    *,
    name: str,
    agents: tuple[str, ...],
    root: Path,
    labels: Mapping[str, str],
    version: str = "",
    container: str = "",
    seconds: float = 0.0,
) -> Path:
    """Writes the result of a run into `history`, and returns the file."""
    from playtester.agents.record import label

    path = history / label(name) / f"{label(report.path.name)}.json"
    about = {
        "file": str(path.resolve()), "root": str(root.resolve()), "name": name, "agents": agents,
        "labels": dict(labels), "version": version,
        "commit": commit_of(root, history), "container": container, "seconds": seconds,
    }  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    _write(path, {"schema": SCHEMA, **dataclasses.asdict(_kept(report.data, about, root))})
    _write(report.path / MARK, about)
    return path


def bring_up_to_date(folder: Path, data: Mapping[str, Any]) -> None:
    """After a new report of a run: if its result was kept, and is still there, it is written again."""
    try:
        about = json.loads((folder / MARK).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    path = Path(about["file"])
    if path.is_file():
        _write(path, {"schema": SCHEMA, **dataclasses.asdict(_kept(data, about, Path(about["root"])))})


def read(history: Path, name: str) -> list[Kept]:
    """All that was kept of one playtest, the oldest first."""
    from playtester.agents.record import label

    names = [one.name for one in dataclasses.fields(Kept)]
    found = []
    for path in (history / label(name)).glob("*.json"):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if value["schema"] != SCHEMA:
                raise ValueError(f"it is in the shape {value['schema']}, not {SCHEMA}")
            one = Kept(**{key: value[key] for key in names if key in value})
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise PlaytesterError(
                f"{path} cannot be read: {error!r}.", "Restore it, or delete it."
            ) from error
        one = dataclasses.replace(
            one,
            agents=tuple(one.agents),
            answered_by=tuple(one.answered_by),
            findings=tuple(one.findings),
        )
        if one.name == name:
            found.append(one)
    return sorted(found, key=lambda one: (one.began, one.run))
