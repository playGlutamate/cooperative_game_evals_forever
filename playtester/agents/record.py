"""Writes down a run while it happens, so that also a run that is cut off can be read.

`transcript.jsonl` has one JSON object per line, in the order in which things happened. Every report is made
from it and from the pictures in `frames/`, so a report can always be made again.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from playtester.agents.interface import JsonObject

RUNS = Path(".playtester") / "runs"
TRANSCRIPT, FRAMES = "transcript.jsonl", "frames"
DEEPEST = 50
NOT_IN_FOLDERS = re.compile(r"[^A-Za-z0-9._-]+")


def plain(value: Any, depth: int = 0) -> Any:
    """The same JSON without what no file or socket can take: broken letters, NaN, endless depth.

    Models do send these. What had to go is null.
    """
    match value:
        case bool() | None:
            return value
        case str():
            return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
        case int():
            return value if abs(value) < 2**53 else None
        case float():
            return value if math.isfinite(value) else None
        case list() | tuple() if depth < DEEPEST:
            return [plain(v, depth + 1) for v in value]
        case Mapping() if depth < DEEPEST:
            return {plain(str(k)): plain(v, depth + 1) for k, v in value.items()}
    return None


def label(text: str) -> str:
    """The text as a part of a file name."""
    return NOT_IN_FOLDERS.sub("-", text).strip("-.")[:60] or "player"


def new_folder(root: Path, name: str = "") -> Path:
    """An empty folder for a run, named after the time. `.playtester` keeps itself out of git."""
    runs = root / RUNS
    runs.mkdir(parents=True, exist_ok=True)
    ignore = root / ".playtester" / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    stem = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S") + (f"-{label(name)}" if name else "")
    for number in range(1, 1000):
        folder = runs / (stem if number == 1 else f"{stem}-{number}")
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        (folder / FRAMES).mkdir()
        return folder
    raise FileExistsError(f"{runs} is full of runs that started at the same second")


class Recorder:
    """Shared by all players of a run, each of which has its own thread."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.began = time.monotonic()
        self._lock = threading.Lock()

    def write(self, kind: str, player: str | None = None, /, **facts: Any) -> None:
        line: JsonObject = {"type": kind}
        if player is not None:
            line["player"] = player
        line["at"] = round(time.monotonic() - self.began, 3)
        line.update(plain(facts))
        text = json.dumps(line, ensure_ascii=False)
        with self._lock, (self.folder / TRANSCRIPT).open("a", encoding="utf-8", newline="\n") as file:
            file.write(text + "\n")

    def frame(self, data: bytes, media_type: str) -> str:
        """Keeps a picture once, however often it was seen, and returns its path inside the run's folder."""
        ending = "jpg" if media_type == "image/jpeg" else "png"
        name = f"{FRAMES}/{hashlib.sha256(data).hexdigest()[:16]}.{ending}"
        path = self.folder / name
        if not path.exists():
            path.write_bytes(data)
        return name


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
