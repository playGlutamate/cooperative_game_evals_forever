"""Reads `playtester.toml`, the only file of settings in a game's repository.

Every setting has a default, and `[game]` needs only one line: how to start the game. A mistake is an error
that names the line, says what is allowed and suggests the nearest real name.
"""

from __future__ import annotations

import dataclasses
import difflib
import re
import tomllib
import types
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, TypeVar, Union, get_args, get_origin, get_type_hints

from playtester.errors import PlaytesterError

FILE_NAME = "playtester.toml"

Way = Literal["adapter", "screen", "python"]


class SettingsError(PlaytesterError):
    """playtester.toml cannot be read as it is."""


@dataclass(frozen=True, slots=True)
class GameSettings:
    """`[game]`: what the game is and how to start it."""

    name: str = ""
    engine: str = ""
    about: str = ""
    """What a new player should know. Replaces what the game says itself, like `name`."""
    command: str | tuple[str, ...] = ()
    url: str = ""
    """A page: an address, or a file such as "dist/index.html". With `command`, that is the page's server."""
    python: str = ""
    """An object in Python, as "module:name"."""
    way: Way | None = None
    by_hand: bool = False
    """A person starts the game, in an editor for example. Then nothing else has to be said."""
    folder: str = "."
    """Where `command` runs."""
    env: Mapping[str, str] = field(default_factory=dict)
    prepare: str | tuple[str, ...] = ()
    """A command that runs to its end before the game starts, such as a build."""
    server: str | tuple[str, ...] = ()
    """For several players with a program each: what they all connect to. It starts once, before them."""
    players: tuple[str, ...] = ()
    """The names of the seats, with `server`. Each program finds its own in PLAYTESTER_PLAYER."""
    seed: int | None = None
    start_seconds: float = 120
    answer_seconds: float = 60

    @property
    def how(self) -> Way:
        """The way to reach the game. If nobody chose one, it follows from the other settings."""
        if self.way is not None:
            return self.way
        if self.python:
            return "python"
        return "screen" if self.url else "adapter"


@dataclass(frozen=True, slots=True)
class ScreenSettings:
    """`[screen]`: for a game that is only seen and clicked."""

    size: str = "1280x720"
    time: Literal["stopped", "running"] = "stopped"
    """Whether the game stands still while the player thinks."""
    speed: Literal["auto"] | float = "auto"
    settle: float = 1
    """The most seconds of game time to wait for a picture that no longer moves."""
    picture: Literal["jpeg", "png"] = "jpeg"


@dataclass(frozen=True, slots=True)
class AgentSettings:
    """`[agent]`: who plays, and for how long."""

    model: str = ""
    """random, claude-..., openai:<name>, script:<file> or replay:<run>."""
    players: tuple[str, ...] = ("first-timer",)
    max_actions: int = 60
    """For each player, like max_minutes."""
    max_minutes: float = 15
    max_cost: float = 1
    """Dollars for the whole run."""
    price: tuple[float, ...] = ()
    """Dollars for a million tokens in and out, for a model whose price we do not know."""
    effort: str = ""
    goal: str = ""
    """What a player goes for, instead of what the game asks for."""
    ask: str = ""
    """What the maker wants to know. The report answers it first."""
    feelings: tuple[str, ...] = ("enjoyment", "confusion")
    """Asked from 0 to 1 during the session. The first two are always there, and you can add your own."""
    feelings_every: int = 5
    """Actions between two questions."""
    feelings_when: Literal["during", "after"] = "during"
    """after: a player hears of feelings only once its play is over, so that nothing interrupts it."""
    taste: bool = False
    """The player also reflects aloud on what the game is like to play, while it goes for the goal."""
    reflect_every: int = 8
    """With taste: actions between two questions."""
    show_state: bool = False
    replay: bool = False
    """A rule: all actions are played again afterwards and must give the same game.

    For games that promise it.
    """
    parallel: int = 4


@dataclass(frozen=True, slots=True)
class ContainerSettings:
    """`[container]`: where the game runs."""

    use: Literal["auto", "docker", "podman", "none"] = "none"
    image: str = ""
    """base, screen, browser, or any image that you have. Empty: the one that fits."""
    dockerfile: str = ""
    packages: tuple[str, ...] = ()
    """Debian packages that the game needs."""
    mounts: tuple[str, ...] = ()
    """More files or folders that the container can read, such as an engine."""
    memory: str = "4g"
    cpus: float = 2
    seconds: float = 3600
    network: bool = False
    writable: bool = False


@dataclass(frozen=True, slots=True)
class GoalSettings:
    """`[goals]`: what a player goes for in `playtester fun`, one goal for each length."""

    short: str = ""
    """Can be reached in about 5 minutes."""
    long: str = ""
    """For about 30 minutes."""


@dataclass(frozen=True, slots=True)
class SegmentSettings:
    """`[segments.<name>]`: a part of the game that is played by itself, with its own start, goal and limits.

    What it leaves out is as under [game] and [agent].
    """

    about: str | None = None
    command: str | tuple[str, ...] | None = None
    url: str | None = None
    python: str | None = None
    env: Mapping[str, str] = field(default_factory=dict)
    """Added to `env` of [game]. A program finds here where to start, such as a saved game."""
    seed: int | None = None
    goal: str | None = None
    ask: str | None = None
    max_actions: int | None = None
    max_minutes: float | None = None
    max_cost: float | None = None
    taste: bool | None = None


@dataclass(frozen=True, slots=True)
class Settings:
    root: Path
    """The folder that holds playtester.toml. Every path in it starts there."""
    game: GameSettings = field(default_factory=GameSettings)
    screen: ScreenSettings = field(default_factory=ScreenSettings)
    agent: AgentSettings = field(default_factory=AgentSettings)
    container: ContainerSettings = field(default_factory=ContainerSettings)
    goals: GoalSettings = field(default_factory=GoalSettings)
    segments: Mapping[str, SegmentSettings] = field(default_factory=dict)
    segment: str = ""
    """The segment that `at` has chosen. Empty: the whole game."""

    def at(self, name: str) -> Settings:
        """The same game, but only this segment of it."""
        if name not in self.segments:
            near = difflib.get_close_matches(name, self.segments, n=1)
            known = f"The segments are: {', '.join(self.segments)}." if self.segments else ""
            raise SettingsError(
                f"There is no segment {name!r} in {self.root / FILE_NAME}.",
                f"Did you mean `{near[0]}`?" if near else known or f"Describe it under [segments.{name}].",
            )
        said = {key: value for key, value in _fields(self.segments[name]).items() if value is not None}
        said["env"] = {**self.game.env, **said["env"]}
        game = {key: value for key, value in said.items() if key in _hints(GameSettings)}
        agent = {key: value for key, value in said.items() if key in _hints(AgentSettings)}
        return dataclasses.replace(
            self,
            game=dataclasses.replace(self.game, **game),
            agent=dataclasses.replace(self.agent, **agent),
            segment=name,
        )

    @property
    def folder(self) -> Path:
        """Where the game's command runs."""
        return (self.root / self.game.folder).resolve()


SECTIONS: Mapping[str, type] = {
    "game": GameSettings,
    "screen": ScreenSettings,
    "agent": AgentSettings,
    "container": ContainerSettings,
    "goals": GoalSettings,
}
SEGMENTS = "segments"


def find_settings(start: Path | None = None) -> Path | None:
    """playtester.toml in this folder, or in the nearest one above it."""
    here = (start or Path.cwd()).resolve()
    return next((path for one in (here, *here.parents) if (path := one / FILE_NAME).is_file()), None)


def load_settings(path: str | Path | None = None) -> Settings:
    """`path` is the file or its folder. Without it, the file is looked for here and in the folders above."""
    if path is None:
        found = find_settings()
        if found is None:
            raise SettingsError(
                f"There is no {FILE_NAME} in {Path.cwd()} or above it.",
                "Go to your game's folder and run `playtester init`.",
            )
    else:
        found = Path(path) / FILE_NAME if Path(path).is_dir() else Path(path)
        if not found.is_file():
            raise SettingsError(f"There is no file {found}.", "Run `playtester init` in your game's folder.")
    try:
        text = found.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise SettingsError(f"{found} cannot be read: {error}", "Save it as a text file in UTF-8.") from error
    return read_settings(text, found)


def read_settings(text: str, path: Path) -> Settings:
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(
            f"{path.name} is not valid TOML: {error}.", _toml_hint(text, str(error))
        ) from None
    reader = _Reader(text, path.name)
    for name in document:
        if name not in SECTIONS and name != SEGMENTS:
            raise reader.unknown(name, {**SECTIONS, SEGMENTS: SegmentSettings}, section=None)
        if not isinstance(document[name], dict):
            raise reader.error(
                None, name, f"`{name}` must be a section", f"Write it as [{name}] on a line of its own."
            )
    settings = Settings(
        root=path.resolve().parent,
        game=reader.section("game", GameSettings, document),
        screen=reader.section("screen", ScreenSettings, document),
        agent=reader.section("agent", AgentSettings, document),
        container=reader.section("container", ContainerSettings, document),
        goals=reader.section("goals", GoalSettings, document),
        segments=reader.segments(document.get(SEGMENTS, {})),
    )
    reader.check_game(settings)
    reader.check_segments(settings)
    return settings


def _toml_hint(text: str, error: str) -> str:
    lines = text.splitlines()
    number = re.search(r"line (\d+)", error)
    line = lines[int(number[1]) - 1].strip() if number and int(number[1]) <= len(lines) else ""
    if "\\" in line:
        return f"In `{line}`, write paths with / or in 'single quotes'. A backslash is special in TOML."
    if re.fullmatch(r"[\w-]+\s*=\s*[A-Za-z./~].*", line) and not line.endswith(("true", "false")):
        return f"In `{line}`, put the text after = in quotes."
    return f"Look at `{line}`." if line else ""


_Section = TypeVar("_Section")


class _Reader:
    def __init__(self, text: str, file: str) -> None:
        self._lines = text.splitlines()
        self._file = file

    def _line(self, section: str | None, key: str) -> int | None:
        """tomllib does not say where a key was, so look for it. Good enough for a message."""
        current = None
        for number, line in enumerate(self._lines, 1):
            if header := re.match(r"\s*\[\[?\s*([^\]]+?)\s*\]", line):
                current = header[1].strip("\"'")
                if current == key and section is None:
                    return number
                if section is not None and re.match(rf"{re.escape(section)}\.\"?{re.escape(key)}\b", current):
                    return number
            elif current == section and re.match(rf"\s*[\"']?{re.escape(key)}[\"']?\s*[=.]", line):
                return number
        return None

    def error(self, section: str | None, key: str, what: str, fix: str) -> SettingsError:
        line = self._line(section, key)
        where = f"{self._file}, line {line}" if line else self._file
        return SettingsError(f"{where}: {what}.", fix)

    def unknown(self, key: str, real: Mapping[str, Any], section: str | None) -> SettingsError:
        there = f"[{section}]" if section else self._file
        what = "setting" if section else "section"
        near = difflib.get_close_matches(key.lower(), real, n=1)
        homes = [name for name, one in SECTIONS.items() if key in _hints(one)]
        if near and near[0] != key:
            fix = f"Did you mean `{near[0]}`?"
        elif homes:
            fix = f"`{key}` belongs under [{homes[0]}]."
        else:
            fix = f"The {what}s are: {', '.join(real)}."
        return self.error(section, key, f"{there} has no {what} `{key}`", fix)

    def section(self, name: str, kind: type[_Section], document: Mapping[str, Any]) -> _Section:
        given = document.get(name, {})
        hints = _hints(kind)
        values = {}
        for key, value in given.items():
            if key not in hints:
                raise self.unknown(key, hints, name)
            try:
                values[key] = _convert(value, hints[key])
            except TypeError:
                raise self.error(
                    name,
                    key,
                    f"`{key}` must be {_words(hints[key])}, but is {value!r}",
                    _example(key, hints[key]),
                ) from None
        return kind(**values)

    def segments(self, tables: Mapping[str, Any]) -> dict[str, SegmentSettings]:
        for name, table in tables.items():
            if not isinstance(table, dict):
                raise self.error(
                    SEGMENTS, name, f"`{name}` must be a section", f"Write it as [{SEGMENTS}.<its name>]."
                )
        return {
            name: self.section(f"{SEGMENTS}.{name}", SegmentSettings, {f"{SEGMENTS}.{name}": table})
            for name, table in tables.items()
        }

    def check_segments(self, settings: Settings) -> None:
        for name, segment in settings.segments.items():
            section = f"{SEGMENTS}.{name}"
            for key in ("command", "url", "python"):
                if getattr(segment, key) is not None and not getattr(settings.game, key):
                    raise self.error(
                        section,
                        key,
                        f"[{section}] has `{key}`, but [game] has none",
                        "A segment starts in the same way as the whole game. Give [game] one too.",
                    )
            if segment.python is not None:
                self.check_python(section, segment.python)
            if segment.seed is not None:
                self.check_seed(section, segment.seed)
            self.check_limits(section, segment)

    def check_limits(self, section: str, given: AgentSettings | SegmentSettings) -> None:
        for key in ("max_actions", "max_minutes", "parallel", "feelings_every"):
            value = getattr(given, key, None)
            if value is not None and value <= 0:
                raise self.error(section, key, f"`{key}` must be more than 0", f"Write {key} = 4.")

    def check_python(self, section: str, python: str) -> None:
        if not re.fullmatch(r"(?!.*\.py$)[\w.]+(:[\w.]+)?", python):
            raise self.error(
                section,
                "python",
                f"`python` must be a module and a name, but is {python!r}",
                'Write python = "my_game:MyGame" for MyGame in my_game.py.',
            )

    def check_seed(self, section: str, seed: int) -> None:
        if not 0 <= seed < 2**31:
            raise self.error(section, "seed", "`seed` must be from 0 to 2147483647", "Write seed = 7.")

    def check_game(self, settings: Settings) -> None:
        game = settings.game
        ways = [name for name in ("command", "url", "python") if getattr(game, name)]
        if not ways and not game.engine and not game.by_hand:
            raise self.error(
                None,
                "game",
                "[game] does not say how to start the game",
                'Add one of: engine = "godot", command = "...", url = "..." or python = "module:name".',
            )
        if game.python and len(ways) > 1:
            other = next(way for way in ways if way != "python")
            raise self.error("game", other, f"[game] has both `python` and `{other}`", "Keep one of them.")
        if game.python:
            self.check_python("game", game.python)
        if (game.way == "python") != (game.how == "python" and bool(game.python)) and game.way is not None:
            raise self.error(
                "game", "way", f"way = {game.way!r} does not fit the other settings", "Leave `way` out."
            )
        if not settings.folder.is_dir():
            raise self.error(
                "game", "folder", f"there is no folder {settings.folder}", "Paths start at this file."
            )
        for key in ("start_seconds", "answer_seconds"):
            if getattr(game, key) <= 0:
                raise self.error(
                    "game", key, f"`{key}` must be more than 0", f"Write {key} = 60, or leave it out."
                )
        if game.seed is not None:
            self.check_seed("game", game.seed)
        if not re.fullmatch(r"[1-9]\d{1,4}x[1-9]\d{1,4}", settings.screen.size):
            raise self.error("screen", "size", "`size` must be width x height", 'Write size = "1280x720".')
        agent = settings.agent
        self.check_limits("agent", agent)
        if len(agent.price) not in (0, 2):
            raise self.error(
                "agent", "price", "`price` must be two numbers", "Write price = [1, 5]: in, out."
            )


def _fields(one: SegmentSettings) -> dict[str, Any]:
    return {each.name: getattr(one, each.name) for each in dataclasses.fields(one)}


def _hints(kind: type) -> dict[str, Any]:
    hints = get_type_hints(kind)
    return {one.name: hints[one.name] for one in dataclasses.fields(kind)}


def _choices(hint: Any) -> tuple[Any, ...]:
    return get_args(hint) if get_origin(hint) in (Union, types.UnionType) else (hint,)


def _convert(value: Any, hint: Any) -> Any:
    for one in _choices(hint):
        origin = get_origin(one)
        if origin is Literal and value in get_args(one):
            return value
        if origin is tuple and isinstance(value, list):
            return tuple(_convert(item, get_args(one)[0]) for item in value)
        if origin is Mapping and isinstance(value, dict):
            if all(
                isinstance(item, str | int | float) and not isinstance(item, bool) for item in value.values()
            ):
                return {key: str(item) for key, item in value.items()}
        elif one is float and isinstance(value, int | float) and not isinstance(value, bool):
            return float(value)
        elif one in (str, int, bool) and type(value) is one:
            return value
    raise TypeError


def _words(hint: Any) -> str:
    names = {str: "a text in quotes", int: "a whole number", float: "a number", bool: "true or false"}
    parts = []
    for one in _choices(hint):
        origin = get_origin(one)
        if origin is Literal:
            parts += [f'"{choice}"' for choice in get_args(one)]
        elif origin is tuple:
            parts.append("a list of texts" if get_args(one)[0] is str else "a list of numbers")
        elif origin is Mapping:
            parts.append("names with texts")
        elif one is not type(None):
            parts.append(names[one])
    return " or ".join(parts)


def _example(key: str, hint: Any) -> str:
    one = _choices(hint)[0]
    origin = get_origin(one)
    if origin is Literal:
        return f'Write {key} = "{get_args(one)[0]}".'
    if origin is tuple:
        return f"Write {key} = " + ('["first", "second"].' if get_args(one)[0] is str else "[1, 5].")
    if origin is Mapping:
        return f'Write {key} = {{ LANGUAGE = "en" }}.'
    return f"Write {key} = " + {str: '"..."', int: "60", float: "60", bool: "true"}[one] + "."
