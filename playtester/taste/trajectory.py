"""One play session in one ordered form, whoever recorded it.

It reads the transcript of a playtest, and also the rollouts of the library, by their file format alone.
What the player said is kept apart from what the game showed: only the player's own words can be a reaction.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playtester.agents.interface import JsonObject, UsageError
from playtester.agents.loop import Image
from playtester.agents.record import FRAMES, TRANSCRIPT
from playtester.taste.contract import Shot

ROLLOUT = "rollout.json"
PLAYER, GAME = "player", "game"
LONGEST_GAME_TEXT = 700  # characters. The judge reads what the player felt, not every map again
LONGEST_ARGUMENTS = 200
PART = 120_000  # characters of one part, about 35,000 tokens
REVIEW = ("summary", "fun", "confusing", "goal", "rules", "answer", "change_first")


@dataclass(frozen=True, slots=True)
class Entry:
    number: int  # its place in the session
    player: str
    action: int  # how many actions the player had done
    who: str  # PLAYER or GAME
    kind: str
    text: str
    frame: str = ""  # the last picture that the player had seen by then

    def shown(self) -> str:
        """One line of JSON, so that no text can pass itself off as another line."""
        text = self.text
        if self.who == GAME and len(text) > LONGEST_GAME_TEXT:
            text = f"{text[:LONGEST_GAME_TEXT]} [... {len(text) - LONGEST_GAME_TEXT} characters more]"
        line = {"line": self.number, "player": self.player, "action": self.action,
                "who": self.who, "kind": self.kind, "text": text}  # fmt: skip
        return json.dumps(line, ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class Trajectory:
    run: str
    game: str
    about: str  # what the game says about itself
    model: str  # who played
    entries: tuple[Entry, ...]
    playtest: bool = True  # False for a rollout, whose folder nobody may write into
    shots: tuple[Shot, ...] = ()  # every picture that a player saw, once for as long as it did not change

    @property
    def spoken(self) -> list[Entry]:
        return [e for e in self.entries if e.who == PLAYER]


def read(folder: Path) -> Trajectory:
    if not (folder / TRANSCRIPT).is_file():
        raise UsageError(f"{folder} holds no {TRANSCRIPT}", "give the folder of a run")
    lines = list(_lines(folder / TRANSCRIPT))
    if (folder / ROLLOUT).is_file():
        return _rollout(folder, lines)
    return _playtest(folder, lines)


def picture(folder: Path, frame: str) -> Image | None:
    """A picture of the run in `folder`, and of no other place, or None."""
    path = (folder / frame).resolve()
    if not frame or path.parent != folder.resolve() / FRAMES or not path.is_file():
        return None
    media_type = "image/jpeg" if path.suffix in (".jpg", ".jpeg") else "image/png"
    return Image(base64.b64encode(path.read_bytes()).decode(), media_type)


def parts(entries: Sequence[Entry], most: int = PART) -> list[list[Entry]]:
    """The session in pieces that a model can read at once, in the order of time."""
    found: list[list[Entry]] = []
    size = 0
    for entry in entries:
        length = len(entry.shown()) + 1
        if not found or size + length > most:
            found.append([])
            size = 0
        found[-1].append(entry)
        size += length
    return found


def _lines(path: Path) -> Iterator[JsonObject]:
    with path.open(encoding="utf-8") as file:
        for text in file:
            try:
                line = json.loads(text)
            except ValueError:
                continue  # the last line of a run that was cut off
            if isinstance(line, dict):
                yield line


class _Writer:
    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.frames: dict[str, list[tuple[int, str]]] = {}
        self.shots: list[Shot] = []

    def see(self, player: str, action: int, frame: str) -> None:
        seen = self.frames.setdefault(player, [])
        if not seen or seen[-1][1] != frame:
            self.shots.append(Shot(player, action, frame))
        seen.append((action, frame))

    def add(self, player: str, action: int, who: str, kind: str, text: Any) -> None:
        text = text if isinstance(text, str) else ""
        if text.strip():
            frame = next((f for at, f in reversed(self.frames.get(player, [])) if at <= action), "")
            self.entries.append(Entry(len(self.entries), player, action, who, kind, text, frame))


def _playtest(folder: Path, lines: list[JsonObject]) -> Trajectory:
    written = _Writer()
    done: dict[str, int] = {}
    models: list[str] = []
    run: JsonObject = {}
    for line in lines:
        kind, player = str(line.get("type")), str(line.get("player", ""))
        if kind == "run":
            run = line
        elif kind == "player":
            models.append(str(line.get("agent", "")))
        if kind in ("run", "player") or not player:
            continue
        step = line.get("step")
        action = step if isinstance(step, int) else done.get(player, 0)
        match kind:
            case "step":
                done[player] = action
                if isinstance(line.get("frame"), str):
                    written.see(player, action, line["frame"])
                written.add(player, action, GAME, kind, _step(line, part=bool(run.get("goal_name"))))
            case "crash" | "hang":
                done[player] = action
                written.add(player, action, GAME, kind, f"{line.get('action')}: {line.get('message')}")
            case "limit":
                written.add(player, action, GAME, kind, line.get("why"))
            case "said" | "thinking":
                written.add(player, action, PLAYER, kind, line.get("text"))
            case "reflection":
                about = ", ".join(map(str, line.get("criteria") or ()))
                written.add(player, action, PLAYER, f"{kind}: {about}" if about else kind, line.get("text"))
            case "note":
                heading = f"note: {line.get('kind')}, {line.get('about')}"
                written.add(player, action, PLAYER, heading, line.get("text"))
            case "feel":
                values = ", ".join(f"{k} {v}" for k, v in (line.get("values") or {}).items())
                written.add(player, action, PLAYER, f"feels {values}", line.get("note"))
            case "review":
                for name in REVIEW:
                    written.add(player, action, PLAYER, f"review: {name}", line.get(name))
    game: JsonObject = run.get("game") or {}
    return Trajectory(
        str(run.get("run") or folder.name), str(game.get("name") or ""), str(game.get("about") or ""),
        ", ".join(dict.fromkeys(m for m in models if m)), tuple(written.entries),
        shots=tuple(written.shots),
    )  # fmt: skip


def _given(arguments: Any) -> str:
    return json.dumps(arguments, ensure_ascii=False)[:LONGEST_ARGUMENTS] if arguments else ""


def _step(line: JsonObject, *, part: bool) -> str:
    news = [f"{line.get('action')} {_given(line.get('arguments'))}".strip()]
    if line.get("ok") is False:
        news.append(f"refused: {line.get('error')}")
    if line.get("status") not in (None, "playing"):
        # Else a judge takes the end of a part for a weak ending of the game.
        what = "the part of the game that this session plays" if part else "the game"
        news.append(f"{what} is {line['status']}")
    news += [f"* {event}" for event in line.get("events") or ()]
    news.append(str(line.get("text") or ""))
    return "\n".join(news).strip()


def _rollout(folder: Path, lines: list[JsonObject]) -> Trajectory:
    """An attempt at one of the library's tasks. An action is a call of a tool."""
    written = _Writer()
    action, about = 0, ""
    for line in lines:
        role, text = line.get("role"), line.get("text")
        if role == "user":
            about = about or str(text or "")
        elif role == "assistant" and "tool" in line:
            action += 1
            written.add("1", action, GAME, "call", f"{line['tool']} {_given(line.get('arguments'))}")
        elif role == "assistant":
            written.add("1", action, PLAYER, "said", text)
        elif role == "tool":
            written.add("1", action, GAME, "result", _plain(line.get("content")))
    # .../<game>/derived_tasks/<task>/rollouts/<model>/<attempt>
    names = folder.resolve().parts
    known = len(names) > 6 and names[-3] == "rollouts"
    game, model = (f"{names[-6]}, {names[-4]}", names[-2]) if known else ("", "")
    return Trajectory(folder.name, game, about, model, tuple(written.entries), playtest=False)


def _plain(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict) and p.get("text"))
    return ""
