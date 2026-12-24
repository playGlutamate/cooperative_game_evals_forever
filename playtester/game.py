"""What a game is to everybody who plays it: agents, people, scripts and reports.

There is one interface for every way to reach a game. A program that speaks the protocol, a program that is
only seen and clicked, and a Python object all look like `Game`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from enum import StrEnum
from types import TracebackType
from typing import Any, Self

from playtester.errors import PlaytesterError

LAST_LINES = 10


class Status(StrEnum):
    PLAYING = "playing"
    WON = "won"
    LOST = "lost"
    OVER = "over"

    def __repr__(self) -> str:
        return repr(self.value)


@dataclass(frozen=True)
class Action:
    """Something a player can do. `arguments` is a JSON Schema of type object."""

    name: str
    description: str = ""
    arguments: Mapping[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})


@dataclass(frozen=True)
class GameInfo:
    """What the game said about itself when it started. A player may know all of it."""

    name: str
    actions: tuple[Action, ...]
    version: str = ""
    engine: str = ""
    about: str = ""
    can: frozenset[str] = frozenset()
    players: tuple[str, ...] = ()
    real_time: bool = False


@dataclass(frozen=True, repr=False)
class Observation:
    """An answer of the game.

    A player may know all of it except `state` and `problems`, which are for the game's maker and the report.
    If `ok` is false the game refused: nothing was done, and `error` says why in words for a player.
    """

    status: Status
    ok: bool = True
    error: str = ""
    text: str = ""
    events: tuple[str, ...] = ()
    screenshot: bytes | None = None
    frames: tuple[bytes, ...] = ()
    state: Mapping[str, Any] | None = None
    problems: tuple[str, ...] = ()
    time: float | None = None
    turn: tuple[str, ...] | None = None
    actions: tuple[Action, ...] | None = None
    """What works from now on, if this answer changed it. `Game.actions()` always knows the current list."""

    def __repr__(self) -> str:
        """Only what is there, and no bytes: this is what a failed test prints."""
        shown = []
        for one in fields(self):
            value = getattr(self, one.name)
            if one.name == "status" or value != one.default:
                if one.name == "screenshot":
                    value = _outline(value)
                elif one.name == "frames":
                    value = f"({', '.join(map(_outline, value))})"
                else:
                    value = repr(value)
                shown.append(f"{one.name}={value}")
        return f"Observation({', '.join(shown)})"

    @property
    def media_type(self) -> str:
        """The type of the screenshot: image/png or image/jpeg."""
        return media_type(self.screenshot or b"")

    @property
    def ended(self) -> bool:
        return self.status is not Status.PLAYING


def _outline(picture: bytes) -> str:
    kind = media_type(picture).removeprefix("image/").upper()
    return f"<{kind}, {max(1, round(len(picture) / 1024))} KB>"


def media_type(picture: bytes) -> str:
    return "image/jpeg" if picture.startswith(b"\xff\xd8") else "image/png"


class GameError(PlaytesterError):
    """The game cannot be played on. `log` holds the last lines that the program printed."""

    def __init__(self, message: str, fix: str = "", *, log: str = "", exit_code: int | None = None) -> None:
        super().__init__(message, fix)
        self.log = log
        self.exit_code = exit_code
        if log.strip():
            # Python shows this below the error, so nobody has to know about `log` to see the reason.
            self.add_note("Its last lines:\n" + "\n".join(log.strip().splitlines()[-20:]))

    def __str__(self) -> str:
        """In a traceback too, what the program said last is what a person needs."""
        last = "\n".join(self.log.strip().splitlines()[-LAST_LINES:])
        return f"{self.message}\n{last}" if last else self.message


class GameNotStarted(GameError):
    """The program could not be started, or never said hello."""


class GameCrashed(GameError):
    """The program ended, or closed its connection, while it was being played. A `reset` starts it again."""


class GameHung(GameError):
    """The game did not answer in time, and has been ended. A `reset` starts it again."""


class ProtocolError(GameError):
    """The game's adapter said something that the protocol does not allow."""


class UnknownAction(ValueError):
    """The game never offered an action with this name."""


Moves = Mapping[str, tuple[str, Mapping[str, Any]]]
"""For each player the name of an action and its arguments."""


class Game(ABC):
    """A running game. Safe to call from several threads: one call at a time reaches the game."""

    @property
    @abstractmethod
    def info(self) -> GameInfo: ...

    @abstractmethod
    def actions(self, player: str | None = None) -> tuple[Action, ...]:
        """What works now."""

    @abstractmethod
    def reset(self, seed: int | None = None, *, screenshot: bool = False) -> Observation:
        """Start again from the beginning, even after a crash. A game that cannot use a seed ignores it."""

    @abstractmethod
    def act(
        self,
        name: str,
        arguments: Mapping[str, Any] | None = None,
        *,
        player: str | None = None,
        screenshot: bool = False,
        frames: int = 0,
    ) -> Observation:
        """Do one action. A refusal has `ok` false; a name that never existed raises UnknownAction."""

    def act_together(self, moves: Moves, *, screenshot: bool = False) -> dict[str, Observation]:
        """One action for each of these players, at the same moment if the game can do that."""
        return {
            player: self.act(name, arguments, player=player, screenshot=screenshot)
            for player, (name, arguments) in moves.items()
        }

    @abstractmethod
    def observe(self, *, player: str | None = None, screenshot: bool = False) -> Observation:
        """What a player sees now. Changes nothing."""

    @abstractmethod
    def close(self) -> None:
        """End the game. Twice is fine, and so is another thread, to stop a call that takes too long."""

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self.close()
