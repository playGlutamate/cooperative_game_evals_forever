"""Lets `playtester` play a game that is written in Python. Copy this file into your game: it needs no other.

Give it an object with

    actions = [{"name": "move", "description": "Walk one step", "arguments": {<JSON Schema>}}]
    def act(self, name, arguments): ...     # do one action
    def observe(self): ...                  # what a player sees now

`act` and `observe` return a text, or a dictionary such as {"text": "...", "status": "won", "events":
["..."]}. If `act` returns nothing, `observe` is asked. For what cannot be done, `act` raises `Refused("There
is a wall.")`.

It may also have `name`, `about`, `version`, `players`, `reset(seed)` or `reset()`, `screenshot()` that
returns the bytes of a PNG or JPEG, and `state()` for what only the game's maker may see. With several
players, all but `reset` and `state` also take `player`.

Then call `serve(game)`. Without PLAYTESTER_ADDRESS it returns False at once, and the game goes on as always.
"""

from __future__ import annotations

import base64
import inspect
import json
import os
import socket
import traceback
from typing import Any

PROTOCOL = "playtester/1"


class Refused(Exception):
    """The player tried something that cannot be done. The message is for the player."""


def where(error: BaseException) -> str:
    """The error, and the lines of the game that led to it, without our own."""
    here = os.path.dirname(os.path.abspath(__file__))
    ours = {os.path.abspath(__file__), os.path.join(here, "plain.py")}
    ours.add(os.path.join(os.path.dirname(os.path.dirname(here)), "games.py"))
    frames = [
        one for one in traceback.extract_tb(error.__traceback__) if os.path.abspath(one.filename) not in ours
    ]
    lines = traceback.format_list(frames[-4:]) + traceback.format_exception_only(error)
    return "".join(lines).strip()


class Host:
    """Answers the requests of the protocol for one game object."""

    def __init__(self, game: Any) -> None:
        self.game = game
        self.players = list(getattr(game, "players", ()))
        self.status: dict[str | None, str] = {}
        # for each player, since two of them may have an action of the same name with choices of their own
        self._later: dict[str | None, dict[str, dict[str, Any]]] = {}

    def hello(self, token: str = "") -> dict[str, Any]:
        game = self.game
        can = [name for name in ("reset", "screenshot", "state") if callable(getattr(game, name, None))]
        if callable(getattr(game, "act_together", None)):
            can.append("together")
        if getattr(game, "replay", None) is True:
            can.append("replay")
        if "reset" in can and inspect.signature(game.reset).parameters:
            can.append("seed")
        hello = {
            "op": "hello",
            "protocol": PROTOCOL,
            "token": token,
            "game": str(getattr(game, "name", None) or type(game).__name__),
            "version": str(getattr(game, "version", "")),
            "engine": str(getattr(game, "engine", "python")),
            "about": str(getattr(game, "about", None) or inspect.cleandoc(type(game).__doc__ or "")),
            "actions": list(game.actions),
            "can": can,
        }
        return {**hello, "players": self.players} if self.players else hello

    def answer(self, request: dict[str, Any]) -> dict[str, Any]:
        """An error in the game's code goes into `problems`. It is raised only if `observe` fails too."""
        try:
            return {"id": request.get("id"), "ok": True, **self._do(request)}
        except Refused as refusal:
            return {"id": request.get("id"), "ok": False, "error": str(refusal) or "That is not possible."}

    def _do(self, request: dict[str, Any]) -> dict[str, Any]:
        op = request.get("op")
        if op == "quit":
            return {}
        if op == "act" and "together" in request:
            return {"players": self._together(request)}
        if op not in ("reset", "act", "observe"):
            raise Refused(f"Unknown op: {op}")
        player = {"player": request.get("player") or self.players[0]} if self.players else {}
        problems: list[str] = []
        result = None
        try:
            if op == "reset":
                if not callable(getattr(self.game, "reset", None)):
                    raise Refused("This game cannot start again by itself.")
                self.status.clear()
                if "seed" in request and inspect.signature(self.game.reset).parameters:
                    self.game.reset(int(request["seed"]))
                else:
                    self.game.reset()
            elif op == "act":
                result = self._act(request, player)
        except Refused:
            raise
        except Exception as error:  # noqa: BLE001 - whatever the game's own code raises is a finding, not our end
            problems.append(where(error))
        if result is None:
            result = self.game.observe(**player)
        answer = {"text": result} if isinstance(result, str) else dict(result)
        answer["status"] = str(answer.get("status", "playing"))
        self.status[player.get("player")] = answer["status"]
        # an observation can bring new actions, for a menu or a shop
        named = {one["name"]: one for one in answer.get("actions") or () if isinstance(one, dict)}
        self._later.setdefault(player.get("player"), {}).update(named)
        if problems:
            answer["problems"] = [*answer.get("problems", ()), *problems]
        if callable(getattr(self.game, "state", None)):
            answer.setdefault("state", self.game.state())
        if request.get("screenshot") and callable(getattr(self.game, "screenshot", None)):
            answer.setdefault("screenshot", self.game.screenshot(**player))
        picture = answer.get("screenshot")
        if isinstance(picture, bytes):
            answer["screenshot"] = base64.b64encode(picture).decode("ascii")
        return answer

    def _together(self, request: dict[str, Any]) -> dict[str, Any]:
        """All players at the same moment, for a game with `act_together({player: (name, arguments)})`."""
        answers: dict[str, dict[str, Any]] = {}
        moves = {}
        for player, move in request["together"].items():
            try:
                moves[player] = (move.get("name"), self._checked(move, player))
            except Refused as refusal:
                answers[player] = {"ok": False, "error": str(refusal)}
        problems = []
        if moves:
            try:
                self.game.act_together(moves)
            except Exception as error:  # noqa: BLE001 - as in _do
                problems = [where(error)]
        for player in moves:
            look = {"op": "observe", "player": player, "screenshot": request.get("screenshot")}
            answers[player] = {"ok": True, **self._do(look)}
        if problems:
            next(iter(answers.values())).setdefault("problems", []).extend(problems)
        return answers

    def _act(self, request: dict[str, Any], player: dict[str, Any]) -> Any:
        arguments = self._checked(request, player.get("player"))
        return self.game.act(request["name"], arguments, **player)

    def _checked(self, request: dict[str, Any], player: str | None) -> dict[str, Any]:
        """The arguments of an act that fits what the game offers."""
        if self.status.get(player, "playing") != "playing":
            raise Refused("The game has ended.")
        name = request.get("name")
        actions = {action["name"]: action for action in self.game.actions}
        for described_to in (*self._later, player):  # what this player was told comes last, and counts
            actions |= self._later.get(described_to, {})
        if name not in actions:
            raise Refused(f"There is no action {name}. The actions are: {', '.join(actions)}.")
        arguments = request.get("arguments") or {}
        described = actions[name].get("arguments") or {}
        for one in described.get("required", ()):
            if one not in arguments:
                raise Refused(f"{name} needs the argument {one}.")
        for one, value in arguments.items():
            choices = described.get("properties", {}).get(one, {}).get("enum")
            if choices and value not in choices:
                raise Refused(f"{one} must be one of: {', '.join(map(str, choices))}.")
        return arguments


class Tester:
    """The connection to the tester, for a game that has its own loop and cannot use `serve`."""

    def __init__(self, address: str) -> None:
        host, _, port = address.rpartition(":")
        self._socket = socket.create_connection((host, int(port)), timeout=10)
        self._socket.settimeout(None)
        self._lines = self._socket.makefile("rb")

    def send(self, message: dict[str, Any]) -> None:
        self._socket.sendall(json.dumps(message, ensure_ascii=False).encode() + b"\n")

    def receive(self) -> dict[str, Any] | None:
        """The next request, or None after the tester has gone."""
        while True:
            try:
                line = self._lines.readline()
            except OSError:
                return None
            if not line:
                return None
            if line.strip():
                message: dict[str, Any] = json.loads(line)
                if message.get("op") == "refused":
                    raise SystemExit(f"playtester refused this game: {message.get('error')}")
                return message

    def close(self) -> None:
        self._lines.close()
        self._socket.close()


def connect_to_tester() -> Tester | None:
    """None without PLAYTESTER_ADDRESS, which is how the game knows that nobody tests it."""
    address = os.environ.get("PLAYTESTER_ADDRESS")
    return Tester(address) if address else None


def serve(game: Any) -> bool:
    """Lets the tester play until it is done. False at once if nobody tests the game."""
    tester = connect_to_tester()
    if tester is None:
        return False
    host = Host(game)
    tester.send(host.hello(os.environ.get("PLAYTESTER_TOKEN", "")))
    while (request := tester.receive()) is not None:
        tester.send(host.answer(request))
        if request.get("op") == "quit":
            break
    tester.close()
    return True
