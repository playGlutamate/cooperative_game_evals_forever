"""What the driver needs from a running game that knows nothing about us: eyes, hands and a clock."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Protocol


class Shot(Protocol):
    """One picture."""

    def is_blank(self) -> bool: ...
    def changed(self, other: Any, /) -> float:
        """Which part is different in the other one, from 0 to 1. Both come from the same game."""
        ...

    def packed(self, kind: str) -> bytes: ...


class CannotStart(Exception):
    """The game could not be started. The message says why, and what to do."""


class Ended(Exception):
    """The program is gone. `code` is its exit code, negative for a signal, None if there is none, as for a
    web page."""

    def __init__(self, reason: str, code: int | None = None) -> None:
        super().__init__(reason)
        self.code = code

    @property
    def crashed(self) -> bool:
        return self.code != 0


@dataclass
class Pad:
    """What a gamepad's hands do now. Sticks go from -1 to 1, and up is +1."""

    buttons: frozenset[str] = frozenset()
    left: tuple[float, float] = (0.0, 0.0)
    right: tuple[float, float] = (0.0, 0.0)


class Body(ABC):
    """A game on a screen. Between `freeze` and `thaw` its time stands still, if that is possible at all."""

    engine = "screen"
    has_gamepad = False

    @abstractmethod
    def start(self) -> None:
        """Start from the very beginning, as a new player, and come back when the game shows something. It
        runs then."""

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def freeze(self) -> None: ...

    @abstractmethod
    def thaw(self) -> None: ...

    @abstractmethod
    def run(self, seconds: float) -> None:
        """Let this much game time pass, and at least so much that the game has seen what the hands do. Raises
        Ended."""

    @abstractmethod
    def time(self) -> float:
        """Seconds of game time since the start."""

    @property
    @abstractmethod
    def size(self) -> tuple[int, int]:
        """Of the picture. Places for the mouse are counted in it. It changes only while time passes."""

    @abstractmethod
    def shot(self) -> Shot: ...

    def quick_shot(self) -> Shot:
        """A picture that is only compared with others, so it may be small."""
        return self.shot()

    def news(self) -> list[str]:
        """What happened since the last call that a player would notice, such as a message box."""
        return []

    def problems(self) -> list[str]:
        """Errors that the game has reported since the last call. For its maker."""
        return []

    def notice(self) -> str:
        """What the player and the maker should know about how this game is run, or nothing."""
        return ""

    def measures(self) -> dict[str, float]:
        """For the maker: how fast the game draws, for example."""
        return {}

    # ---- the game's own voice. A web page may have one, see page.js ----

    def look(self) -> dict[str, Any]:
        """What the game says about itself now: text, status, events, state, actions, controls and about."""
        return {}

    def act(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Begin one of the game's own actions: {"done": bool, "refused": str}."""
        return {"done": True, "refused": f"There is no action {name}."}

    def progress(self) -> dict[str, Any]:
        """How that action stands."""
        return {"done": True}

    # ---- hands ----

    @abstractmethod
    def key(self, name: str, *, down: bool) -> None: ...

    @abstractmethod
    def character(self, letter: str, *, down: bool) -> None: ...

    @abstractmethod
    def move(self, x: int, y: int) -> None: ...

    @abstractmethod
    def move_by(self, right: int, down: int) -> None: ...

    @abstractmethod
    def button(self, name: str, *, down: bool, clicks: int = 1) -> None: ...

    @abstractmethod
    def wheel(self, right: int, down: int) -> None: ...

    def pad(self, state: Pad) -> None:
        raise NotImplementedError
