"""The base class every playable environment extends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum

from interfaces.serialization import JsonObject, content_hash


class Status(StrEnum):
    PLAYING = "playing"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True, slots=True)
class Action:
    """One input from one player. `args` holds anything beyond the name, such as a click position."""

    name: str
    player: int = 0
    args: JsonObject = field(default_factory=dict)

    def to_json(self) -> JsonObject:
        return {"name": self.name, "player": self.player, "args": self.args}

    @classmethod
    def from_json(cls, data: JsonObject) -> Action:
        return cls(name=str(data["name"]), player=int(data.get("player", 0)), args=dict(data.get("args", {})))


@dataclass(frozen=True, slots=True)
class StepResult:
    state: JsonObject
    status: Status
    changed: bool
    message: str = ""


class GameEnvironment(ABC):
    """A deterministic, headless game.

    Laws every subclass must keep (checked by `core.probes`):
    1. The same seed and actions always give the same states.
    2. `state()` is JSON and complete: `load_state(state())` resumes exactly.
    3. No wall clock, no network, no display. Rendering is optional and never changes state.
    """

    @abstractmethod
    def reset(self, seed: int = 0) -> JsonObject: ...

    @abstractmethod
    def step(self, action: Action) -> StepResult: ...

    @abstractmethod
    def state(self) -> JsonObject: ...

    @abstractmethod
    def load_state(self, state: JsonObject) -> None: ...

    @abstractmethod
    def status(self) -> Status: ...

    @abstractmethod
    def action_names(self) -> tuple[str, ...]: ...

    def render_png(self) -> bytes:
        raise NotImplementedError(f"{type(self).__name__} has no pixel renderer")

    def state_hash(self) -> str:
        return content_hash(self.state())
