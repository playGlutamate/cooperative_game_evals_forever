"""The small interface between whoever plays and the game.

A player gets a `Session`: a prompt, a list of tools, and `call`. It never touches the game itself, so the
limits, the recording and the wall in front of hidden state are the same for a model, a script and dice.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.agents.session import Session

JsonObject = dict[str, Any]


class UsageError(PlaytesterError):
    """Something the person typed or left out."""


class PlayerError(PlaytesterError):
    """The player could not go on: no login, or the model's server failed. Never the game's fault."""


class ActionLike(Protocol):
    @property
    def name(self) -> str: ...
    @property
    def description(self) -> str: ...
    @property
    def arguments(self) -> Mapping[str, Any]: ...


class GameInfoLike(Protocol):
    @property
    def name(self) -> str: ...
    @property
    def version(self) -> str: ...
    @property
    def engine(self) -> str: ...
    @property
    def about(self) -> str: ...
    @property
    def actions(self) -> Sequence[ActionLike]: ...
    @property
    def can(self) -> Collection[str]: ...


class ObservationLike(Protocol):
    @property
    def ok(self) -> bool: ...
    @property
    def status(self) -> str: ...
    @property
    def text(self) -> str: ...
    @property
    def error(self) -> str | None: ...
    @property
    def events(self) -> Sequence[str]: ...
    @property
    def problems(self) -> Sequence[str]: ...
    @property
    def state(self) -> Any: ...
    @property
    def screenshot(self) -> bytes | None: ...


class GameLike(Protocol):
    @property
    def info(self) -> GameInfoLike: ...
    def actions(self) -> Sequence[ActionLike]:
        """What works now. `info.actions` is what worked at the start."""

    def reset(self, seed: int | None = None, *, screenshot: bool = False) -> ObservationLike: ...
    def act(
        self, name: str, arguments: JsonObject | None = None, *, screenshot: bool = False
    ) -> ObservationLike: ...
    def observe(self, *, screenshot: bool = False) -> ObservationLike: ...
    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class Picture:
    data: bytes
    media_type: str = "image/png"


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    description: str
    schema: JsonObject = field(default_factory=lambda: {"type": "object", "properties": {}})


@dataclass(frozen=True, slots=True)
class Reply:
    """What a player gets back from a call."""

    text: str
    picture: Picture | None = None
    is_error: bool = False


class Player(Protocol):
    """Somebody who can play. `play` returns when the player is done, and raises only `PlayerError`."""

    @property
    def name(self) -> str:
        """As the person typed it: `random`, `claude-haiku-5-5`, `openai:qwen3`."""

    @property
    def kind(self) -> str:
        """`model`, `random`, `script` or `outside`. Only a model and an outside agent have opinions."""

    def play(self, session: Session) -> None: ...
