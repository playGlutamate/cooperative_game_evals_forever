"""Runs inside a session container: turns JSON lines into calls on a `GameSession`."""

from __future__ import annotations

import json
import sys
from abc import ABC, abstractmethod

from interfaces import ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, canonical_json


class GameSession(ABC):
    """One live game shared by one or more players."""

    @abstractmethod
    def tools(self) -> list[ToolSpec]: ...

    @abstractmethod
    def call(self, call: ToolCall) -> ToolResult:
        """Bad arguments must return `is_error=True`, not raise."""

    def leave(self, player: int) -> None:  # noqa: B027 - optional hook
        """This player has stopped for good. Shared games must stop waiting for them."""

    @abstractmethod
    def export(self) -> JsonObject:
        """Everything the verifier needs, normally the ordered list of actions."""


def serve(session: GameSession) -> None:
    for line in sys.stdin:
        request = json.loads(line)
        reply: JsonObject
        match request["op"]:
            case "describe":
                reply = {"tools": [t.to_json() for t in session.tools()]}
            case "call":
                reply = session.call(ToolCall.from_json(request)).to_json()
            case "leave":
                session.leave(int(request["player"]))
                reply = {}
            case "export":
                reply = session.export()
            case other:
                raise ValueError(f"unknown op {other!r}")
        print(canonical_json(reply), flush=True)
