"""What every game looks like from the inside, however it is reached. It follows PROTOCOL.md.

Agent 2 owns this file. Code that plays (`agents/`, `commands/`) uses only `Game`, so an adapter, a screen
and a Python object are all the same to it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

Status = Literal["playing", "won", "lost", "over"]


@dataclass(frozen=True)
class Action:
    """`arguments` is a JSON Schema of type object."""

    name: str
    description: str = ""
    arguments: dict[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})


@dataclass(frozen=True)
class About:
    """What the game says when it connects: the message `hello`."""

    game: str
    actions: tuple[Action, ...]
    version: str = ""
    engine: str = ""
    about: str = ""
    can: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Observation:
    """`screenshot` is a PNG. `state` is for the game's maker: never show it to an agent unless they ask."""

    status: Status
    text: str = ""
    screenshot: bytes | None = None
    events: tuple[str, ...] = ()
    state: dict[str, Any] | None = None


@runtime_checkable
class Game(Protocol):
    """A game that is running. `act` raises ActionRefusedError if the action cannot be done now."""

    about: About

    def reset(self, seed: int | None = None) -> Observation: ...
    def act(self, name: str, arguments: dict[str, Any] | None = None) -> Observation: ...
    def observe(self, *, screenshot: bool = True) -> Observation: ...
    def close(self) -> None: ...
