"""Does it happen again? Repeats exact actions in a fresh game, without a model and without cost.

After a crash: a model can be wrong about a bug. The same actions that crash the game a second time are a
fact, and the shortest list of them that still does is the best present for whoever has to fix it.

With the rule `replay`: everything that was done is done again, and every answer has to be the same. Only a
game that promises this, by `replay` in what it can do, is held to it.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, TypeVar

from playtester.agents.interface import JsonObject, UsageError
from playtester.agents.session import Failure, failure_kind
from playtester.errors import PlaytesterError
from playtester.game import Action, Game, GameError, GameInfo, Moves, Observation, UnknownAction

MOST_TRIES = 40
MOST_SECONDS = 90.0
MOST_FAILURES = 3  # that are looked at, over all players


@dataclass(slots=True)
class Confirmed:
    tries: int = 0  # with the whole list of actions
    happened: int = 0
    steps: list[JsonObject] = field(default_factory=list)  # the shortest list that we found
    shortened: bool = False


@dataclass(slots=True)
class Confirmer:
    open_game: Callable[[], Game]
    seed: int | None
    most_seconds: float = MOST_SECONDS
    tries: int = 0
    _until: float = 0.0

    def check(self, failure: Failure) -> Confirmed:
        """Twice with all the actions, then with fewer and fewer."""
        self._until = time.monotonic() + self.most_seconds
        self.tries = 0
        result = Confirmed(steps=failure.steps)
        for _ in range(2):
            if self._spent():
                break
            result.tries += 1
            result.happened += self._fails(failure.steps, failure.kind)
        # Only what happens every time can be made shorter. Otherwise luck would look like a cause.
        if result.happened == result.tries and result.happened and failure.kind == "crash":
            shorter = self._shorten(failure.steps, failure.kind)
            result.shortened = len(shorter) < len(failure.steps)
            result.steps = shorter
        return result

    def _spent(self) -> bool:
        return self.tries >= MOST_TRIES or time.monotonic() > self._until

    def _shorten(self, steps: list[JsonObject], kind: str) -> list[JsonObject]:
        """Leaves out ever smaller parts, and keeps what is still enough for the crash."""
        size = len(steps) // 2
        while size >= 1:
            start = 0
            while start < len(steps):
                if self._spent():
                    return steps
                fewer = steps[:start] + steps[start + size :]
                if fewer and self._fails(fewer, kind):
                    steps = fewer
                else:
                    start += size
            size //= 2
        return steps

    def _fails(self, steps: list[JsonObject], kind: str) -> bool:
        self.tries += 1
        game = None
        try:
            game = self.open_game()
            game.reset(self.seed if "seed" in game.info.can else None)
            for number, step in enumerate(steps, 1):
                try:
                    game.act(step["name"], step["arguments"])
                except GameError as error:
                    # A crash before the last action is another crash.
                    return failure_kind(error) == kind and number == len(steps)
        except (GameError, UnknownAction):
            return False
        finally:
            if game is not None:
                game.close()
        return False


# The rule `replay`

COMPARED = ("ok", "error", "status", "text", "events", "turn", "time", "state")
"""Not pictures, which a graphics card may draw a little differently, and not `problems`: they are no play."""
MOST_REPLAY_SECONDS = 600.0

Seen = dict[str, str]
Answer = TypeVar("Answer", Observation, dict[str, Observation])


@dataclass(frozen=True, slots=True)
class Call:
    """One thing that was asked of the game, and what each field of the answer was, as a hash."""

    do: Callable[[Game], Observation | dict[str, Observation]]
    action: int  # how many actions there were by then, this one included
    seen: Seen


@dataclass(frozen=True, slots=True)
class Replayed:
    """What came of playing it again."""

    result: Literal["confirmed", "differs", "not checked"]
    actions: int = 0
    action: int | None = None  # the first that led to something else; 0 is the start
    fields: tuple[str, ...] = ()
    why: str = ""

    def __str__(self) -> str:
        """`confirmed`, `differs at action 7: state`, or `not checked: the game did not start again`."""
        if self.result == "differs":
            where = f"at action {self.action}" if self.action else "at the start"
            return f"differs {where}: {', '.join(self.fields)}"
        return self.result + (f": {self.why}" if self.why else "")

    def to_json(self) -> JsonObject:
        return {
            "result": self.result,
            "actions": self.actions,
            "action": self.action,
            "fields": list(self.fields),
            "why": self.why,
        }


def _seen(answer: Observation | dict[str, Observation]) -> Seen:
    each = answer.items() if isinstance(answer, dict) else [("", answer)]
    return {
        f"{player} {name}".strip(): hashlib.sha256(_text(getattr(one, name)).encode()).hexdigest()
        for player, one in each
        for name in COMPARED
    }


def _text(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


class RecordedGame(Game):
    """A game that remembers what was asked of it, so that the same can be asked again."""

    def __init__(self, game: Game) -> None:
        self._game = game
        self._order = threading.RLock()  # players of one game act from threads of their own
        self.calls: list[Call] = []
        self.actions_done = 0

    @property
    def info(self) -> GameInfo:
        return self._game.info

    def actions(self, player: str | None = None) -> tuple[Action, ...]:
        return self._game.actions(player)

    def reset(self, seed: int | None = None, *, screenshot: bool = False) -> Observation:
        return self._keep(
            lambda game: game.reset(seed), lambda game: game.reset(seed, screenshot=screenshot), 0
        )

    def act(
        self,
        name: str,
        arguments: Mapping[str, Any] | None = None,
        *,
        player: str | None = None,
        screenshot: bool = False,
        frames: int = 0,
    ) -> Observation:
        given = json.loads(json.dumps(dict(arguments or {})))
        return self._keep(
            lambda game: game.act(name, given, player=player),
            lambda game: game.act(name, given, player=player, screenshot=screenshot, frames=frames),
            1,
        )

    def act_together(self, moves: Moves, *, screenshot: bool = False) -> dict[str, Observation]:
        given = {who: (name, json.loads(json.dumps(dict(what)))) for who, (name, what) in moves.items()}
        return self._keep(
            lambda game: game.act_together(given),
            lambda game: game.act_together(given, screenshot=screenshot),
            len(given),
        )

    def observe(self, *, player: str | None = None, screenshot: bool = False) -> Observation:
        return self._keep(
            lambda game: game.observe(player=player),
            lambda game: game.observe(player=player, screenshot=screenshot),
            0,
        )

    def _keep(self, again: Callable[[Game], Answer], now: Callable[[Game], Answer], actions: int) -> Answer:
        with self._order:
            try:
                answer = now(self._game)
            except GameError as error:
                self.actions_done += actions
                self.calls.append(Call(again, self.actions_done, _failed(error)))
                raise
            self.actions_done += actions
            self.calls.append(Call(again, self.actions_done, _seen(answer)))
            return answer

    def close(self) -> None:
        # without the lock: this may have to stop a call that hangs
        self._game.close()


def _failed(error: GameError) -> Seen:
    return {failure_kind(error): "yes"}


class Replays:
    """The rule for one run: opens its games, remembers them, and plays them again at the end."""

    def __init__(self, open_game: Callable[[], Game]) -> None:
        self._open = open_game
        self._games: list[RecordedGame] = []

    def open(self) -> Game:
        game = self._open()
        if "replay" not in game.info.can:
            name = game.info.name
            game.close()
            raise UsageError(
                f"{name} does not promise that the same actions give the same game, so it cannot be replayed",
                "leave the rule `replay` out. If the game does keep that promise, its adapter says so with "
                "`replay` in `can`, or in Python with replay = True in the class",
            )
        recorded = RecordedGame(game)
        self._games.append(recorded)
        return recorded

    def check(self, most_seconds: float = MOST_REPLAY_SECONDS) -> Replayed:
        """The first difference in any game that was played, or that there is none."""
        until = time.monotonic() + most_seconds
        played = [game for game in self._games if game.actions_done]
        results = [_play_again(self._open, list(game.calls), until) for game in played]
        if not results:
            return Replayed("not checked", why="nobody did anything")
        worst = {"differs": 0, "not checked": 1, "confirmed": 2}
        found = min(results, key=lambda one: worst[one.result])
        if found.result == "confirmed":
            return Replayed("confirmed", sum(one.actions for one in results))
        return found


def _play_again(open_game: Callable[[], Game], calls: list[Call], until: float) -> Replayed:
    actions = calls[-1].action
    try:
        game = open_game()
    except PlaytesterError as error:
        return Replayed("not checked", actions, why=f"the game did not start again: {error.message}")
    with game:
        for call in calls:
            if time.monotonic() > until:
                return Replayed("not checked", actions, why=f"no time was left after action {call.action}")
            try:
                seen = _seen(call.do(game))
            except GameError as error:
                seen = _failed(error)
            except (UnknownAction, ValueError):
                seen = {"actions": "the action does not exist"}
            if seen != call.seen:
                names = seen.keys() | call.seen.keys()
                fields = tuple(sorted(name for name in names if seen.get(name) != call.seen.get(name)))
                return Replayed("differs", actions, call.action, fields)
    return Replayed("confirmed", actions)
