"""Makes a game out of ordinary Python: a class, an object, a module or a Gymnasium environment.

Nobody has to write an adapter first. This is what is understood:

- Public methods are the actions. Type hints and defaults say what they take, docstrings what they do.
  Methods that start with get_, is_, has_ or can_ are left out, and so are those that need something other
  than plain values.
- What a player sees is what `observe`, `render`, `view` or `as_text` returns or prints, or else
  `str(game)`. What an action returns or prints is shown too.
- The game has ended when `status`, `won`, `lost`, `winner`, `game_over` or `done` says so.
- An action that raises ValueError, or an exception that the game itself defines, was refused.
- A new game is `reset()` or `new_game()`, or else the class is called again. Python's `random` gets the
  seed.
- With `players` and methods that take `player`, several can play. `turn` or `current_player` says whose
  turn it is.

An object that has `actions`, `act` and `observe` says all of this itself: see playtester_adapter.py.
"""

from __future__ import annotations

import contextlib
import copy
import enum
import importlib
import inspect
import io
import json
import linecache
import random
import re
import sys
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, Union, get_args, get_origin

from playtester.adapters.python.environment import HeadlessGame, is_game_environment
from playtester.adapters.python.playtester_adapter import Refused
from playtester.errors import PlaytesterError

VIEWS = (
    "observe",
    "render",
    "view",
    "as_text",
    "to_text",
    "text",
    "show",
    "display",
    "board_text",
    "describe",
)
RESETS = ("reset", "new_game", "restart")
STATUSES = ("status", "outcome", "result")
WON = ("won", "is_won", "has_won")
LOST = ("lost", "is_lost", "has_lost", "dead", "is_dead")
OVER = ("game_over", "is_over", "is_game_over", "over", "finished", "is_finished", "done", "is_done")
TURNS = ("turn", "current_player", "active_player")
OTHERS = (
    "players",
    "act_together",
    "replay",
    "winner",
    "screenshot",
    "state",
    "about",
    "name",
    "version",
    "close",
    "run",
    "main",
    "play",
)
QUESTIONS = ("get_", "is_", "has_", "can_", "_")
NO_ACTIONS = {*VIEWS, *RESETS, *STATUSES, *WON, *LOST, *OVER, *TURNS, *OTHERS}
WORDS = {
    "won": {"won", "win", "victory", "success", "solved", "complete", "completed"},
    "lost": {"lost", "lose", "loss", "defeat", "dead", "failed", "failure"},
    "over": {"over", "game_over", "finished", "done", "ended", "draw", "tie"},
}
PLAIN: dict[Any, str] = {int: "integer", float: "number", bool: "boolean", str: "string"}


def as_game(thing: Any) -> Any:
    """`thing` itself if it can be played as it is, or something that plays it."""
    if isinstance(thing, type) or (
        callable(thing) and not hasattr(thing, "act") and not _is_environment(thing)
    ):
        made = thing()
        return made if _speaks_for_itself(made) else _wrapped(made, thing)
    return thing if _speaks_for_itself(thing) else _wrapped(thing, None)


def _speaks_for_itself(thing: Any) -> bool:
    actions = inspect.getattr_static(thing, "actions", None)
    return callable(getattr(thing, "act", None)) and actions is not None and not callable(actions)


def _is_environment(thing: Any) -> bool:
    return hasattr(thing, "action_space") and callable(getattr(thing, "step", None))


def _wrapped(thing: Any, make: Callable[[], Any] | None) -> Any:
    if is_game_environment(thing):
        return HeadlessGame(thing)
    return Environment(thing) if _is_environment(thing) else PlainGame(thing, make)


# Arguments


def _schema(hint: Any, default: Any) -> dict[str, Any] | None:
    """A JSON Schema for one argument. None if a player cannot give such a thing."""
    if hint is inspect.Parameter.empty:
        if default is inspect.Parameter.empty or default is None:
            return {"description": "a number or a text"}
        return _schema(type(default), default)
    if hint in PLAIN:
        return {"type": PLAIN[hint]}
    if hint is Any:
        return {}
    origin, inner = get_origin(hint), get_args(hint)
    if origin is Literal:
        return {"enum": list(inner)}
    if isinstance(hint, type) and issubclass(hint, enum.Enum):
        return {"type": "string", "enum": [one.name for one in hint]}
    if origin in (Union, types.UnionType):
        choices = [one for one in inner if one is not type(None)]
        return _schema(choices[0], default) if len(choices) == 1 else {}
    if origin in (list, tuple, set, frozenset, Sequence) or hint in (list, tuple):
        items = _schema(inner[0], inspect.Parameter.empty) if inner else {}
        schema: dict[str, Any] | None = None if items is None else {"type": "array", "items": items}
        if schema and origin is tuple and Ellipsis not in inner:
            schema |= {"minItems": len(inner), "maxItems": len(inner)}
        return schema
    return None


def _value(value: Any, hint: Any) -> Any:
    """What a player gave, as the method wants it."""
    origin, inner = get_origin(hint), get_args(hint)
    if hint is int and isinstance(value, float):
        return int(value)
    if isinstance(hint, type) and issubclass(hint, enum.Enum):
        return hint[value]
    if origin in (Union, types.UnionType):
        choices = [one for one in inner if one is not type(None)]
        return _value(value, choices[0]) if len(choices) == 1 and value is not None else value
    if isinstance(value, list) and (origin or hint) in (tuple, set, frozenset):
        items = [_value(one, inner[0]) if inner else one for one in value]
        return (origin or hint)(items)
    if isinstance(value, list) and inner:
        return [_value(one, inner[0]) for one in value]
    return value


class _Method:
    """A method that is an action."""

    def __init__(self, name: str, call: Callable[..., Any]) -> None:
        self.name = name
        self.parameters = inspect.signature(call).parameters
        try:
            hints = typing.get_type_hints(call)
        except (NameError, TypeError):
            hints = {}
        self.hints = {one: hints.get(one, parameter.annotation) for one, parameter in self.parameters.items()}
        self.takes_player = "player" in self.parameters
        self.needs_player = self.takes_player and self.parameters["player"].default is inspect.Parameter.empty
        lines = inspect.cleandoc(call.__doc__ or "").split("\n\n")
        self.description = " ".join(lines[0].split())
        self.schema = self._describe()

    def _describe(self) -> dict[str, Any] | None:
        properties: dict[str, Any] = {}
        required: list[str] = []
        for name, one in self.parameters.items():
            if name == "player" or one.kind in (one.VAR_KEYWORD, one.VAR_POSITIONAL):
                continue
            schema = _schema(self.hints[name], one.default)
            if one.default is one.empty:
                if schema is None:
                    return None
                required.append(name)
            if schema is not None:
                properties[name] = schema
        return {"type": "object", "properties": properties, "required": required}

    def values(self, arguments: Mapping[str, Any]) -> dict[str, Any]:
        return {name: _value(value, self.hints[name]) for name, value in arguments.items()}


# Games


def picture_bytes(value: Any) -> bytes | None:
    """A PNG from what games return as a picture: bytes, a Pillow image or a NumPy array."""
    if isinstance(value, bytes):
        return value
    if hasattr(value, "shape") and hasattr(value, "dtype"):
        from PIL import Image

        shape = value.shape
        if (
            str(value.dtype) != "uint8"
            or len(shape) not in (2, 3)
            or (len(shape) == 3 and shape[2] not in (3, 4))
        ):
            return None
        value = Image.fromarray(value)
    if not callable(getattr(value, "save", None)):
        return None
    if max(value.size) > 1280:
        value = value.copy()
        value.thumbnail((1280, 1280))
    file = io.BytesIO()
    value.save(file, "PNG")
    return file.getvalue()


def _has_own(thing: Any, name: str) -> bool:
    return any(name in vars(kind) for kind in type(thing).__mro__[:-1])


class PlainGame:
    """A class, an object or a module, played through its own methods."""

    engine = "python"

    def __init__(self, thing: Any, make: Callable[..., Any] | None) -> None:
        self._thing = thing
        self._make = make
        self._module = thing if inspect.ismodule(thing) else None
        kind = thing if self._module else type(thing)
        self.name = str(getattr(thing, "name", "") or getattr(kind, "__name__", "game").rpartition(".")[2])
        self.about = str(getattr(thing, "about", "") or inspect.cleandoc(kind.__doc__ or ""))
        self.replay = getattr(thing, "replay", None) is True
        self._methods = self._find_methods()
        if not self._methods:
            raise PlaytesterError(
                f"{self.name} has no method that a player could use",
                "Give it public methods with plain arguments, or `actions`, `act` and `observe`.",
            )
        several = any(method.takes_player for method in self._methods.values())
        players = self._read(("players",)) if several else None
        for name, method in self._methods.items():
            if method.needs_player and not players:
                raise PlaytesterError(
                    f"`{name}` of {self.name} wants a `player`, but {self.name} does not say who plays",
                    'Add one line to the class: players = (0, 1), or the names: players = ("red", "blue").',
                )
        self._players = {str(getattr(one, "name", one)): one for one in players or ()}
        self.players = tuple(self._players)
        self._view = next((name for name in VIEWS if self._can_call(name)), None)
        self._news: list[str] = []
        self._first: Any = None
        if make is None and self._module is None and not any(map(self._can_call, RESETS)):
            try:
                self._first = copy.deepcopy(thing)
            except Exception as error:
                raise PlaytesterError(
                    f"{self.name} cannot start again: it has no `reset`, and a copy fails ({error})",
                    "Give the class and not an object, or add a method `reset`.",
                ) from error
        if self._picture() is not None:
            self.screenshot = self._picture
        if self.players and callable(getattr(thing, "act_together", None)):
            self.act_together = self._act_together

    def _find_methods(self) -> dict[str, _Method]:
        found = {}
        for name in dir(self._thing):
            if name.startswith(QUESTIONS) or name in NO_ACTIONS:
                continue
            kind = inspect.getattr_static(self._thing, name)
            call = None if isinstance(kind, property) else getattr(self._thing, name)
            if not (inspect.ismethod(call) or inspect.isfunction(call)):
                continue
            if self._module and call.__module__ != self._module.__name__:
                continue
            method = _Method(name, call)
            if method.schema is not None:
                found[name] = method
        return found

    def _can_call(self, name: str) -> bool:
        call = getattr(self._thing, name, None)
        if not callable(call):
            return isinstance(call, str)
        needed = [one for one in inspect.signature(call).parameters.values() if one.default is one.empty]
        return all(
            one.name == "player" or one.kind in (one.VAR_KEYWORD, one.VAR_POSITIONAL) for one in needed
        )

    def _read(self, names: Sequence[str], player: str | None = None) -> Any:
        """The first of these attributes or methods that says something."""
        for name in names:
            if not hasattr(self._thing, name) or not (
                callable(getattr(self._thing, name)) <= self._can_call(name)
            ):
                continue
            value = getattr(self._thing, name)
            if callable(value):
                takes = "player" in inspect.signature(value).parameters
                value = value(player=self._players.get(player or "", player)) if takes else value()
            if value is not None:
                return value
        return None

    @property
    def actions(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "description": method.description, "arguments": method.schema}
            for name, method in self._methods.items()
        ]

    def reset(self, seed: int = 0) -> None:
        random.seed(seed)
        self._news = []
        own = next((name for name in RESETS if self._can_call(name)), None)
        with self._listening():
            if own is not None:
                call = getattr(self._thing, own)
                call(**({"seed": seed} if "seed" in inspect.signature(call).parameters else {}))
            elif self._make is not None:
                takes = "seed" in inspect.signature(self._make).parameters
                self._thing = self._make(seed=seed) if takes else self._make()
            elif self._module is not None:
                importlib.reload(self._module)
            else:
                self._thing = copy.deepcopy(self._first)

    @contextlib.contextmanager
    def _listening(self) -> Any:
        """What the game prints is for the player."""
        heard = io.StringIO()
        with contextlib.redirect_stdout(heard):
            yield heard
        self._news += [line.rstrip() for line in heard.getvalue().splitlines() if line.strip()]

    def act(self, name: str, arguments: Mapping[str, Any], player: str | None = None) -> None:
        method = self._methods[name]
        values = method.values(arguments)
        if method.takes_player and player is not None:
            values["player"] = self._players[player]
        elif player is not None and (turn := self._turn()) is not None and player not in turn:
            raise Refused("It is not your turn.")
        self._news = []
        try:
            with self._listening():
                result = getattr(self._thing, name)(**values)
        except Exception as error:
            if self._is_a_rule(error):
                raise Refused(str(error) or type(error).__name__) from error
            raise
        if result is not None and result is not True and result is not self._thing:
            self._news.append(str(result) if isinstance(result, str) else f"{name}: {result}")

    def _act_together(self, moves: Mapping[str, tuple[str, Mapping[str, Any]]]) -> None:
        ready = {
            self._players[who]: (name, self._methods[name].values(given))
            for who, (name, given) in moves.items()
        }
        self._news = []
        with self._listening():
            self._thing.act_together(ready)

    def _is_a_rule(self, error: Exception) -> bool:
        """Whether the game said no, and has not simply failed: it raised this itself, on purpose."""
        own_module = self._module.__name__ if self._module else type(self._thing).__module__
        if type(error).__module__ == own_module:
            return True
        trace = error.__traceback__
        while trace is not None and trace.tb_next is not None:
            trace = trace.tb_next
        if trace is None or not isinstance(error, ValueError):
            return False
        line = linecache.getline(trace.tb_frame.f_code.co_filename, trace.tb_lineno)
        return re.search(r"\braise\b", line) is not None

    def _turn(self) -> list[str] | None:
        turn = self._read(TURNS)
        if turn is None or not self.players:
            return None
        if isinstance(turn, int) and not isinstance(turn, bool) and turn not in self._players.values():
            return [self.players[turn % len(self.players)]]
        return [name for name, one in self._players.items() if one == turn or name == str(turn)] or None

    def _status(self, player: str | None) -> str:
        winner = self._read(("winner",), player)
        if winner is not None and winner is not False:
            if self.players:
                return "won" if winner == self._players.get(player or "") or str(winner) == player else "lost"
            return "over"
        said = self._read(STATUSES, player)
        word = str(getattr(said, "value", said)).lower() if said is not None else ""
        name = str(getattr(said, "name", "")).lower()
        for status, words in WORDS.items():
            if word in words or name in words:
                return status
        for status, names in (("won", WON), ("lost", LOST), ("over", OVER)):
            if self._read(names, player) is True:
                return status
        return "playing"

    def _picture(self, player: str | None = None) -> bytes | None:
        with contextlib.redirect_stdout(io.StringIO()):
            return picture_bytes(self._read(("screenshot", *VIEWS), player))

    def state(self) -> dict[str, Any]:
        """What the object holds, for the report."""
        kept: dict[str, Any] = {}
        if self._module is not None or not hasattr(self._thing, "__dict__"):
            return kept
        for name, value in vars(self._thing).items():
            with contextlib.suppress(TypeError, ValueError):
                if len(json.dumps(value)) < 2000:
                    kept[name] = value
        return kept

    def observe(self, player: str | None = None) -> dict[str, Any]:
        text: Any = ""
        if self._view is not None:
            heard = io.StringIO()
            with contextlib.redirect_stdout(heard):
                seen = self._read((self._view,), player)
            text = heard.getvalue().rstrip() if seen is None or picture_bytes(seen) else seen
        elif self._module is None and _has_own(self._thing, "__str__"):
            text = str(self._thing)
        elif self._module is None and _has_own(self._thing, "__repr__"):
            text = repr(self._thing)
        answer: dict[str, Any] = dict(text) if isinstance(text, Mapping) else {"text": str(text)}
        if "status" not in answer:
            answer["status"] = self._status(player)
        answer["events"] = [*answer.get("events", ()), *self._news]
        self._news = []
        if self.players and "turn" not in answer and (turn := self._turn()) is not None:
            answer["turn"] = turn
        return answer


class Environment:
    """A Gymnasium environment: `reset`, `step` and `action_space`."""

    engine = "gymnasium"

    def __init__(self, env: Any) -> None:
        self._env = env
        inner = getattr(env, "unwrapped", env)
        self.name = str(getattr(getattr(env, "spec", None), "id", "") or type(inner).__name__)
        self.about = inspect.cleandoc(type(inner).__doc__ or "")
        self._space = env.action_space
        meanings = getattr(inner, "get_action_meanings", None)
        self._names = [str(one).lower() for one in meanings()] if callable(meanings) else []
        self.actions = self._describe()
        self._last: Any = None
        space = getattr(env, "observation_space", None)
        looks = len(getattr(space, "shape", None) or ()) == 3 and str(getattr(space, "dtype", "")) == "uint8"
        if looks or getattr(env, "render_mode", None) == "rgb_array":
            self.screenshot = self._picture
        self._reward, self._total, self._ended = 0.0, 0.0, False

    def _describe(self) -> list[dict[str, Any]]:
        if self._names:
            return [{"name": name, "description": f"Action {i}"} for i, name in enumerate(self._names)]
        count = getattr(self._space, "n", None)
        shape = getattr(self._space, "shape", None)
        start = int(getattr(self._space, "start", 0))
        if count is not None and not shape:
            schema = {"type": "integer", "minimum": start, "maximum": start + int(count) - 1}
        elif shape:
            schema = {"type": "array", "description": f"Numbers in the shape {tuple(shape)}: {self._space}"}
        else:
            schema = {"description": str(self._space)}
        arguments = {"type": "object", "properties": {"action": schema}, "required": ["action"]}
        return [{"name": "step", "description": "Do one step in the environment", "arguments": arguments}]

    def reset(self, seed: int = 0) -> None:
        self._last, _ = self._env.reset(seed=seed)
        self._reward, self._total, self._ended = 0.0, 0.0, False

    def act(self, name: str, arguments: Mapping[str, Any]) -> None:
        action = self._names.index(name) if self._names else arguments["action"]
        if isinstance(action, float) and action.is_integer():
            action = int(action)
        if isinstance(action, list):
            action = sys.modules["numpy"].asarray(action, dtype=self._space.dtype)
        if not self._space.contains(action):
            raise Refused(
                f"{arguments.get('action', name)} is not one of the possible actions: {self._space}."
            )
        self._last, reward, ended, cut, _ = self._env.step(action)
        self._reward = float(reward)
        self._total += self._reward
        self._ended = bool(ended or cut)

    def observe(self) -> dict[str, Any]:
        drawn = self._env.render() if getattr(self._env, "render_mode", None) == "ansi" else None
        text = drawn if isinstance(drawn, str) else ""
        if not text and picture_bytes(self._last) is None:
            text = f"Observation: {self._last}"
        return {
            "text": f"{text}\nReward so far: {self._total:g}".strip()[:4000],
            "status": "over" if self._ended else "playing",
            "events": [f"Reward: {self._reward:g}"] if self._reward else [],
        }

    def _picture(self) -> bytes | None:
        drawn = self._env.render() if getattr(self._env, "render_mode", None) == "rgb_array" else None
        return picture_bytes(self._last if drawn is None else drawn)
