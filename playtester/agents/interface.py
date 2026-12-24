"""The small interface between whoever plays and the game.

A player gets a `Session`: a prompt, a list of tools, and `call`. It never touches the game itself, so the
limits, the recording and the wall in front of hidden state are the same for a model, a script and dice.
"""

from __future__ import annotations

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
    """What a player gets back from a call.

    `refused` is the game's own no, such as a wall. `is_error` is a call that could not be made at all. Agents
    take an error for a fault of the tool, so the two are kept apart.
    """

    text: str
    picture: Picture | None = None
    is_error: bool = False
    refused: bool = False


class Player(Protocol):
    """Somebody who can play. `play` returns when the player is done, and raises only `PlayerError`."""

    @property
    def name(self) -> str:
        """As the person typed it: `random`, `claude-haiku-5-5`, `openai:qwen3`."""

    @property
    def kind(self) -> str:
        """`model`, `random`, `script` or `outside`. Only a model and an outside agent have opinions."""

    def play(self, session: Session) -> None: ...
