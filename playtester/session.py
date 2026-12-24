"""One `Game` for everything that speaks the protocol, wherever it runs."""

from __future__ import annotations

import contextlib
import dataclasses
import threading
from collections.abc import Mapping
from typing import Any, Protocol

from playtester import messages
from playtester.containers import Box
from playtester.controls import tidy_arguments
from playtester.game import (
    Action,
    Game,
    GameCrashed,
    GameError,
    GameHung,
    GameInfo,
    Moves,
    Observation,
    ProtocolError,
    Status,
    UnknownAction,
)
from playtester.wire import BadMessage, ConnectionLost, Link, NoAnswer

QUIT_PATIENCE = 5.0


@dataclasses.dataclass(frozen=True)
class Running:
    """A game that has said hello, and the program that runs it, if we started one."""

    link: Link
    box: Box | None = None


class Start(Protocol):
    """Starts the game. `seed` is for a game that takes one only at its start."""

    def __call__(self, seed: int | None = None) -> Running: ...


class ProtocolGame(Game):
    """`name` and `about` replace what the game says about itself."""

    def __init__(
        self,
        start: Start,
        *,
        answer_seconds: float = 60,
        seed: int | None = None,
        name: str = "",
        about: str = "",
    ) -> None:
        self._name, self._about = name, about
        self._start = start
        self._seconds = answer_seconds
        self._default_seed = seed
        self._lock = threading.RLock()
        self._closed = False
        self._next_id = 1
        self._running: Running | None = None
        self._fresh = False
        self._connect(seed)

    def _connect(self, seed: int | None) -> None:
        running = self._start(seed)
        self._started_with = seed
        faults = messages.hello_faults(running.link.hello)
        if faults:
            self._end(running)
            raise ProtocolError("The game's hello is not right: " + "; ".join(faults) + ".")
        self._running = running
        info = messages.read_hello(running.link.hello)
        self._info = dataclasses.replace(info, name=self._name or info.name, about=self._about or info.about)
        self._known = {action.name: action for action in self._info.actions}
        # Two players may each have an action of the same name, with choices of their own.
        self._own: dict[str | None, dict[str, Action]] = {}
        self._now: dict[str | None, tuple[Action, ...]] = {}
        self._status: dict[str | None, Status] = {}
        self._fresh = True
        if self._closed:
            self._stop()

    @property
    def info(self) -> GameInfo:
        return self._info

    def actions(self, player: str | None = None) -> tuple[Action, ...]:
        return self._now.get(player, self._info.actions)

    def reset(self, seed: int | None = None, *, screenshot: bool = False) -> Observation:
        with self._lock:
            seed = self._default_seed if seed is None else seed
            if self._running is None and not self._closed:
                self._connect(seed)
            can_reset = "reset" in self._info.can
            other_seed = "seed" in self._info.can and seed != self._started_with
            if not can_reset and (other_seed or not self._fresh):
                self._stop()
                self._connect(seed)
            self._now.clear()
            self._status.clear()
            player = self._info.players[0] if self._info.players else None
            if not can_reset:
                return self.observe(player=player, screenshot=screenshot)
            request: dict[str, Any] = {"op": "reset"}
            if seed is not None and "seed" in self._info.can:
                request["seed"] = seed
            answer = self._ask(request, player=player, screenshot=screenshot)
            if not answer.ok:
                raise ProtocolError(
                    f"The game says that it can reset, but refused: {answer.error}", log=self._log()
                )
            return answer

    def act(
        self,
        name: str,
        arguments: Mapping[str, Any] | None = None,
        *,
        player: str | None = None,
        screenshot: bool = False,
        frames: int = 0,
    ) -> Observation:
        with self._lock:
            self._check_player(player)
            request = self._act_request(name, arguments, player)
            if isinstance(request, Observation):
                return request
            if frames and "frames" in self._info.can:
                request["frames"] = frames
            return self._ask({"op": "act", **request}, player=player, screenshot=screenshot)

    def act_together(self, moves: Moves, *, screenshot: bool = False) -> dict[str, Observation]:
        with self._lock:
            for player in moves:
                self._check_player(player)
            if "together" not in self._info.can:
                return super().act_together(moves, screenshot=screenshot)
            requests = {player: self._act_request(*move, player) for player, move in moves.items()}
            seen = {player: one for player, one in requests.items() if isinstance(one, Observation)}
            fine = {player: one for player, one in requests.items() if not isinstance(one, Observation)}
            if fine:
                message: dict[str, Any] = {"op": "act", "together": fine}
                if screenshot and "screenshot" in self._info.can:
                    message["screenshot"] = True
                what = "an act of several players"
                players = self._send(message, what, changes=True).get("players")
                if not isinstance(players, dict) or not fine.keys() <= players.keys():
                    raise self._failure(
                        ProtocolError,
                        'The answer to `together` must hold "players", with each player who acted.',
                    )
                seen |= {player: self._read(players[player], player, what) for player in fine}
            return {player: seen[player] for player in moves}

    def _act_request(
        self, name: str, arguments: Mapping[str, Any] | None, player: str | None
    ) -> dict[str, Any] | Observation:
        """What to send to the game, or why it is not worth sending."""
        if name not in self._known:
            real = ", ".join(one.name for one in self.actions(player))
            raise UnknownAction(f"There is no action `{name}`. The actions are: {real}.")
        now = {one.name: one for one in self.actions(player)}
        if name not in now:
            possible = ", ".join(now) or "nothing"
            return self._refusal(player, f"`{name}` is not possible now. Possible now: {possible}.")
        tidy = tidy_arguments(name, arguments or {})
        if fault := messages.argument_fault(now[name].arguments, tidy, name):
            return self._refusal(player, fault)
        return {"name": name, "arguments": tidy}

    def observe(self, *, player: str | None = None, screenshot: bool = False) -> Observation:
        with self._lock:
            self._check_player(player)
            return self._ask({"op": "observe"}, player=player, screenshot=screenshot, changes=False)

    def _check_player(self, player: str | None) -> None:
        players = self._info.players
        if players and player not in players:
            raise ValueError(f"This game has several players. Say which one: {', '.join(players)}.")
        if not players and player is not None:
            raise ValueError("This game has only one player, so leave `player` out.")

    def _refusal(self, player: str | None, why: str) -> Observation:
        return Observation(self._status.get(player, Status.PLAYING), ok=False, error=why)

    def _ask(
        self, request: dict[str, Any], *, player: str | None, screenshot: bool, changes: bool = True
    ) -> Observation:
        if player is not None and request["op"] != "reset":
            request["player"] = player
        if screenshot and "screenshot" in self._info.can:
            request["screenshot"] = True
        what = f"`{request['name']}`" if request["op"] == "act" else f"a request to {request['op']}"
        return self._read(self._send(request, what, changes=changes), player, what)

    def _send(self, request: dict[str, Any], what: str, *, changes: bool) -> dict[str, Any]:
        running = self._running
        if running is None:
            raise GameCrashed("The game is not running any more. A reset starts it again.")
        self._fresh = self._fresh and not changes
        request["id"] = self._next_id
        self._next_id += 1
        try:
            return running.link.ask(request, self._seconds)
        except NoAnswer:
            raise self._failure(
                GameHung, f"The game did not answer {what} within {self._seconds:g} seconds."
            ) from None
        except ConnectionLost as lost:
            raise self._failure(GameCrashed, str(lost) or f"The game ended during {what}") from lost.__cause__
        except BadMessage as error:
            raise self._failure(
                ProtocolError, f"The game's answer to {what} is not right: {error}."
            ) from None

    def _read(self, answer: Mapping[str, Any], player: str | None, what: str) -> Observation:
        faults = messages.answer_faults(answer, self._known)
        if faults:
            raise self._failure(
                ProtocolError, f"The game's answer to {what} is not right: {'; '.join(faults)}."
            )
        known = self._known | self._own.get(player, {})
        observation = messages.read_answer(answer, known, self._status.get(player, Status.PLAYING))
        if observation.ok:
            self._status[player] = observation.status
        if observation.actions is not None:
            described = {action.name: action for action in observation.actions}
            self._known |= described
            self._own.setdefault(player, {}).update(described)
            self._now[player] = observation.actions
        return observation

    def _log(self) -> str:
        box = self._running.box if self._running else None
        return box.log() if box else ""

    def _failure(self, kind: type[GameError], message: str) -> GameError:
        running, code = self._running, None
        if self._closed:
            # how the call failed depends on where it was at that moment, and says nothing
            return GameCrashed("The game has been closed.")
        if running and running.box:
            # a crashing program closes its connection a moment before it ends
            code = running.box.wait(3) if kind is GameCrashed else running.box.exit_code
        if running and running.box and running.box.reason:
            message = message.rstrip(".") + f": {running.box.reason}."
        elif kind is GameCrashed and running and running.box:
            message += f", with exit code {code}." if code is not None else ". It closed the connection."
        elif kind is GameCrashed and not message.endswith("."):
            message += "."
        log = self._log()
        self._stop()
        return kind(message, log=log, exit_code=code)

    def _stop(self) -> None:
        running, self._running = self._running, None
        if running:
            self._end(running)

    @staticmethod
    def _end(running: Running) -> None:
        running.link.close()
        if running.box:
            running.box.close()

    def close(self) -> None:
        self._closed = True
        running = self._running
        if running is None:
            return
        # another thread may wait for an answer and hold the lock; then the closed connection wakes it
        if self._lock.acquire(blocking=False):
            try:
                with contextlib.suppress(ConnectionLost, NoAnswer, BadMessage):
                    running.link.ask({"id": self._next_id, "op": "quit"}, QUIT_PATIENCE)
                if running.box:
                    running.box.wait(1)
            finally:
                self._lock.release()
        self._stop()
