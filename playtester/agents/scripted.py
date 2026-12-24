"""Players that need no model: dice, a list of moves, and the moves of an earlier run.

They have no opinions. They find crashes, errors, dead ends and actions that do nothing, and cost nothing.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playtester.agents.interface import JsonObject, Tool, UsageError
from playtester.agents.record import RUNS, TRANSCRIPT
from playtester.agents.session import AGAIN, LOOK, Session

KEYS = ("up", "down", "left", "right", "space", "enter", "escape", "w", "a", "s", "d", "e")
RUDE_TEXTS = ("", " ", "0", "-1", "null", "<b>x</b>", "ä€🎮", "A" * 300)
LONGEST_WAIT = 2.0  # seconds of game time in one action. More only makes the playtest slow
SAME_AGAIN = 0.4  # how often it does something that has shown it something new before
LATEST = 12  # of the actions that worked
TIRED = 4  # times without anything new, before it gives up what had worked
WEIGHTS = {"press": 5, "input": 5, "click": 2}  # most games are played with a few keys
CANDIDATES = 6  # how many ways to act are thrown before the least tried one is taken


def invent(
    schema: Any, dice: random.Random, size: tuple[int, int] | None = None, *, rude: bool = False
) -> Any:
    """A value that fits a JSON Schema. A rude player prefers the largest, the smallest and the strange."""
    if not isinstance(schema, dict):
        return None
    if "const" in schema:
        return schema["const"]
    if schema.get("enum"):
        return dice.choice(schema["enum"])
    for several in ("anyOf", "oneOf"):
        if schema.get(several):
            return invent(dice.choice(schema[several]), dice, size, rude=rude)
    kind = schema.get("type", "object" if "properties" in schema else "string")
    if isinstance(kind, list):
        kind = dice.choice(kind)
    match kind:
        case "object":
            needed = set(schema.get("required") or ())
            return {
                name: invent(
                    {**rule, "name": name} if isinstance(rule, dict) else rule, dice, size, rude=rude
                )
                for name, rule in (schema.get("properties") or {}).items()
                if name in needed or _is_place(rule) or dice.random() < 0.3
            }
        case "array":
            least = int(schema.get("minItems", 1))
            most = int(schema.get("maxItems", max(least, 2)))
            items = schema.get("items", {})
            if isinstance(items, dict) and not items.get("enum") and schema.get("name") in ("keys", "key"):
                items = {"enum": list(KEYS)}
            return [
                invent(items, dice, size, rude=rude) for _ in range(dice.randint(least, max(least, most)))
            ]
        case "integer" | "number":
            low, high = _range(schema, size)
            if rude and dice.random() < 0.5:
                value: float = dice.choice([low, high])
            else:
                value = dice.uniform(low, high)
            return round(value) if kind == "integer" else round(value, 2)
        case "boolean":
            return dice.random() < 0.5
        case "null":
            return None
    if schema.get("name") == "key":
        return dice.choice(KEYS)
    return dice.choice(RUDE_TEXTS) if rude else dice.choice(["a", "hello", "1", "yes"])


def _is_place(rule: Any) -> bool:
    """Half a place on the screen is no place."""
    return isinstance(rule, dict) and rule.get("format") in ("screen-x", "screen-y")


def _range(schema: JsonObject, size: tuple[int, int] | None) -> tuple[float, float]:
    form = schema.get("format")
    if size and form in ("screen-x", "screen-y"):
        return 0, size[0 if form == "screen-x" else 1] - 1
    low, high = schema.get("minimum"), schema.get("maximum")
    if schema.get("name") == "seconds":
        least = min(max(float(low or 0), 0.1), float(high or LONGEST_WAIT))
        return least, max(least, min(float(high or LONGEST_WAIT), LONGEST_WAIT))
    if low is None and high is None:
        return 0, 10
    if low is None:
        return float(high or 0) - 10, float(high or 0)
    return float(low), float(low) + 10 if high is None else float(high)


@dataclass(slots=True)
class RandomPlayer:
    """Acts at random, but prefers what it has tried least where it is, and what has worked before.

    Of all the keys on a keyboard, a game knows a few. Nothing tells the dice which, so they have to notice.
    """

    seed: int = 0
    rude: bool = False
    name: str = "random"
    kind: str = "random"

    def play(self, session: Session) -> None:
        dice = random.Random(self.seed)
        tried: Counter[tuple[str, str]] = Counter()
        known: set[str] = {session.scene}
        useful: list[tuple[str, JsonObject]] = []  # what led to a new scene, the latest last
        idle = 0
        while True:
            # `do` is a list of the other controls, and its schema does not say what each of them needs.
            actions = [t for t in session.possible if t.name != "do"] or session.possible
            names = {t.name for t in actions}
            again = [u for u in useful if u[0] in names]
            if again and session.status == "playing" and dice.random() < SAME_AGAIN:
                tool, arguments = dice.choice(again[-LATEST:])
            else:
                tool, arguments = self._choose(actions, session, dice, tried)
            session.call(tool, arguments)
            if session.scene not in known:
                known.add(session.scene)
                if tool != AGAIN and (tool, arguments) not in useful:
                    useful.append((tool, arguments))
                idle = 0
            elif (tool, arguments) in useful:
                idle += 1
                if idle >= TIRED:  # It has walked into a corner, for example.
                    useful.remove((tool, arguments))
                    idle = 0
            if session.over or session.closing:
                session.end((session.closing or "finished").rstrip("."))
                return

    def _choose(
        self, actions: list[Tool], session: Session, dice: random.Random, tried: Counter[tuple[str, str]]
    ) -> tuple[str, JsonObject]:
        if not actions or session.status != "playing" or (self.rude and dice.random() < 0.02):
            return AGAIN, {}
        place = session.place
        options = []
        for _ in range(CANDIDATES):
            tool = dice.choices(actions, [WEIGHTS.get(t.name, 1) for t in actions])[0]
            options.append((tool.name, invent(tool.schema, dice, session.size, rude=self.rude) or {}))
        chosen = min(options, key=lambda o: tried[place, json.dumps(o, sort_keys=True)])
        tried[place, json.dumps(chosen, sort_keys=True)] += 1
        return chosen


def parse_moves(text: str, source: str) -> list[tuple[str, JsonObject]]:
    """An action a line: `move direction=up`, or `{"name": "move", "arguments": {...}}`. `#` comments."""
    moves: list[tuple[str, JsonObject]] = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("{"):
            try:
                given = json.loads(line)
                moves.append((str(given["name"]), dict(given.get("arguments") or {})))
            except (ValueError, KeyError, TypeError) as error:
                raise UsageError(f"{source}, line {number}: needs a name and arguments: {line}") from error
            continue
        name, *pairs = line.split()
        arguments: JsonObject = {}
        for pair in pairs:
            key, equals, value = pair.partition("=")
            if not equals:
                raise UsageError(f"{source}, line {number}: write arguments as name=value, not {pair!r}")
            try:
                arguments[key] = json.loads(value)
            except ValueError:
                arguments[key] = value
        moves.append((name, arguments))
    if not moves:
        raise UsageError(f"{source} holds no actions")
    return moves


def write_moves(steps: list[JsonObject]) -> str:
    return "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in steps)


@dataclass(slots=True)
class ScriptedPlayer:
    """Does a list of actions in order, then stops."""

    moves: list[tuple[str, JsonObject]]
    name: str = "script"
    kind: str = field(default="script")

    def play(self, session: Session) -> None:
        for name, arguments in self.moves:
            before = len(session.failures)
            session.call(name, arguments)
            if session.over or session.closing:
                session.end((session.closing or "finished").rstrip("."))
                return
            if len(session.failures) > before:
                session.end("the game failed, so the rest of the moves would mean something else")
                return
        session.end("the moves are done")


@dataclass(slots=True)
class IdlePlayer:
    """Only waits: with the game's action `wait` if it has one, and otherwise by doing nothing at all.

    A goal that it reaches is no goal.
    """

    name: str = "idle"
    kind: str = "script"

    def play(self, session: Session) -> None:
        while not (session.over or session.closing) and session.status == "playing":
            wait = next((tool for tool in session.possible if tool.name == "wait"), None)
            if wait is None:
                break
            arguments = invent(wait.schema, random.Random(0)) or {}
            if seconds := (wait.schema.get("properties") or {}).get("seconds"):
                arguments["seconds"] = max(seconds.get("minimum", 0), min(seconds.get("maximum", 1), 1))
            if session.call(wait.name, arguments).is_error:
                break
        session.end((session.closing or "it only waited").rstrip("."))


def script(path: Path) -> ScriptedPlayer:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read the moves in {path}: {error}") from error
    return ScriptedPlayer(parse_moves(text, str(path)), f"script:{path.name}")


def lines_of(folder: Path) -> Iterator[JsonObject]:
    """The transcript of a run. A last line that was cut off is left out."""
    try:
        text = (folder / TRANSCRIPT).read_text(encoding="utf-8")
    except OSError as error:
        raise UsageError(f"there is no transcript in {folder}: {error.strerror}") from error
    for line in text.split("\n"):
        if line.strip():
            try:
                yield json.loads(line)
            except ValueError:
                continue


def find_run(name: str, root: Path) -> Path:
    """A run by its path, its name, or the word `last`."""
    runs = root / RUNS
    if name in ("", "last", "latest"):
        folders = sorted(p for p in runs.glob("*") if (p / TRANSCRIPT).exists()) if runs.is_dir() else []
        if not folders:
            raise UsageError(f"there are no runs in {runs} yet: `playtester run` makes one")
        return folders[-1]
    for folder in (Path(name), root / name, runs / name):
        if (folder / TRANSCRIPT).exists():
            return folder
    raise UsageError(f"there is no run called {name!r} in {runs}")


def replay(name: str, root: Path) -> ScriptedPlayer:
    """The moves of one player of an earlier run: `last`, `<run>` or `<run>/<player>`."""
    try:
        folder, player = find_run(name, root), None
    except UsageError:
        run, slash, player = name.rpartition("/")
        if not slash:
            raise
        folder = find_run(run, root)
    moves: list[tuple[str, JsonObject]] = []
    for line in lines_of(folder):
        if line["type"] not in ("step", "crash", "hang") or line.get("action") in ("start", LOOK):
            continue
        player = player or line["player"]
        if line["player"] == player:
            moves.append((line["action"], line["arguments"]))
    if not moves:
        raise UsageError(f"nobody called {player!r} did anything in {folder}")
    return ScriptedPlayer(moves, f"replay:{folder.name}/{player}")
