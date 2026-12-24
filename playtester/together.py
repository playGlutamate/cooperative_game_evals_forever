"""Several players in one game, together or against each other. Each of them gets a `Game` of its own.

Such a seat looks like any game for one player, so agents, sessions and reports need to know nothing about the
others. Behind the seats is either one game that knows several players, or one server with a client for each.

- In a game with turns, an answer comes when it is this player's turn again, and shows what the others did.
- In a game without turns, everybody's actions begin together, so that a quick thinker has no advantage.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Literal

from playtester.errors import PlaytesterError
from playtester.game import Action, Game, GameCrashed, GameError, GameInfo, Observation, Status, UnknownAction

if TYPE_CHECKING:
    from playtester.containers import Box
    from playtester.settings import Settings

Mode = Literal["multi", "co-op"]
Move = tuple[str, Mapping[str, Any]]
# How long somebody waits for the others. A model that thinks takes seconds, and one that is gone never comes.
PATIENCE = 180.0
TALK = Action(
    "talk",
    "Say something to the other players. They hear it with their next answer",
    {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
)


class Table:
    """What the seats share: who is still there, whose turn it is, and what each wants to do."""

    def __init__(self, names: Sequence[str], mode: Mode, patience: float = PATIENCE) -> None:
        self.names = tuple(names)
        self.mode = mode
        self.patience = patience
        self.changed = threading.Condition()
        self.here = set(names)
        self.inbox: dict[str, list[str]] = {name: [] for name in names}
        self.votes: set[str] = set()
        self.round = 0  # how often a start was begun
        self.started = 0  # and how often it was done
        self.over: set[str] = set(names)  # who has nothing left to play. At the start: everybody
        self.moves: dict[str, Move] = {}
        self.results: dict[str, Observation | BaseException] = {}
        self.acting: frozenset[str] = frozenset()
        self.failure: GameError | None = None
        self.uninformed: set[str] = set()

    # Everything below is called with `changed` held.

    def fail(self, error: GameError) -> None:
        """The game is gone for everybody, and everybody is told once."""
        self.failure, self.uninformed, self.over = error, set(self.here), set(self.names)
        self.moves.clear()
        self.votes.clear()
        self.changed.notify_all()

    def tell_failure(self, name: str) -> None:
        if self.failure is not None and name in self.uninformed:
            self.uninformed.discard(name)
            raise self.failure

    def tell(self, sender: str, text: str) -> None:
        for name in self.here - {sender}:
            self.inbox[name].append(text)
        self.changed.notify_all()

    def news(self, name: str) -> tuple[str, ...]:
        found, self.inbox[name] = tuple(self.inbox[name]), []
        return found

    def ready(self) -> bool:
        """Whether everybody who is still playing has chosen a move."""
        playing = self.here - self.over
        return bool(self.moves) and not self.acting and playing <= self.moves.keys()


class Seat(Game):
    """One player's view. `_restart`, `_together` and `_leave` are what the two kinds do differently."""

    def __init__(self, table: Table, name: str, info: GameInfo) -> None:
        self._table = table
        self._name = self.seat = name
        self._info = replace(info, about=self._about(info.about), players=())

    def _about(self, about: str) -> str:
        others = [name for name in self._table.names if name != self._name]
        if not others:
            return about
        who = "The other player is" if len(others) == 1 else "The other players are"
        goal = (
            "You play together and share one goal."
            if self._table.mode == "co-op"
            else "You play against each other."
        )
        who = (
            f"{who} {_and(others)}: not a part of the game, but played by somebody else right now. In a game "
            "without turns you all move at the same moment, so what you see next shows everybody's moves."
        )
        return f"{about}\n\nYou are {self._name}. {who} {goal}".strip()

    @property
    def info(self) -> GameInfo:
        return replace(self._info, actions=self._with_talk(self._info.actions))

    def _with_talk(self, actions: tuple[Action, ...]) -> tuple[Action, ...]:
        """People who play together talk. Not if the game has a way of its own, and not between rivals."""
        own = {"talk", "say", "chat", "speak", "tell", "message", "send_message", "ping"}
        if self._table.mode != "co-op" or own & {action.name for action in actions}:
            return actions
        return (*actions, TALK)

    # What each kind has to say

    def _act_all(self, moves: dict[str, Move], options: Mapping[str, Any]) -> dict[str, Observation]:
        raise NotImplementedError

    def _restart(self, seed: int | None) -> None:
        raise NotImplementedError

    def _see(self, *, screenshot: bool = False) -> Observation:
        raise NotImplementedError

    def _end(self) -> None:
        raise NotImplementedError

    def _look(self, *, screenshot: bool = False) -> Observation:
        """If the game is gone, everybody shall know."""
        try:
            return self._see(screenshot=screenshot)
        except GameError as error:
            with self._table.changed:
                if self._table.failure is None:
                    self._table.fail(error)
                self._table.uninformed.discard(self._name)
            raise

    # What a player does

    def observe(self, *, player: str | None = None, screenshot: bool = False) -> Observation:
        with self._table.changed:
            self._table.tell_failure(self._name)
        return self._with_news(self._look(screenshot=screenshot))

    def reset(self, seed: int | None = None, *, screenshot: bool = False) -> Observation:
        """One player alone cannot start everybody's game again, so this is a vote."""
        table, me = self._table, self._name
        with table.changed:
            # Whoever starts again knows already that the game is gone.
            table.uninformed.discard(me)
            before = table.round
            if me not in table.votes and before and me not in table.over:
                table.tell(me, f"[tester] {me} would like to start the game again.")
            table.votes.add(me)
            if me not in table.over and not table.here <= table.votes:
                waiting = _and(sorted(table.here - table.votes))
                error = f"The game starts again only when {waiting} wants that too. Until then it goes on."
                return Observation(Status.PLAYING, ok=False, error=error)
            table.changed.notify_all()
            end = time.monotonic() + table.patience
            while table.round == before and not table.here <= table.votes:
                if not table.changed.wait(max(0.0, end - time.monotonic())):
                    table.votes.discard(me)
                    waiting = _and(sorted(table.here - table.votes))
                    error = f"The game has not started again, because {waiting} did not want it yet."
                    return Observation(Status.OVER, ok=False, error=error)
            starts = table.round == before
            if starts:
                table.round += 1
        if starts:
            try:
                self._restart(seed)
            except GameError as error:
                with table.changed:
                    table.fail(error)
                    table.tell_failure(me)
            with table.changed:
                table.votes.clear()
                table.moves.clear()
                table.failure = None
                table.over = set(table.names) - table.here
                table.acting = frozenset()
                table.started = table.round
                table.changed.notify_all()
        else:
            with table.changed:
                table.changed.wait_for(
                    lambda: table.started == table.round or me in table.uninformed, table.patience
                )
                table.tell_failure(me)
        return self._with_news(self._until_my_turn(screenshot=screenshot))

    def act(
        self,
        name: str,
        arguments: Mapping[str, Any] | None = None,
        *,
        player: str | None = None,
        screenshot: bool = False,
        frames: int = 0,
    ) -> Observation:
        table, me = self._table, self._name
        given = dict(arguments or {})
        if name == TALK.name and TALK in self.info.actions:
            with table.changed:
                table.tell(me, f'{me} says: "{str(given.get("text", ""))[:500]}"')
                hears = _and(sorted(table.here - {me}))
            seen = self.observe(screenshot=screenshot)
            sent = (
                f"[tester] {hears} will hear it with the next answer."
                if hears
                else "[tester] Nobody is here."
            )
            return replace(seen, events=(sent, *seen.events))
        with table.changed:
            table.tell_failure(me)
        if name not in {action.name for action in (*self.info.actions, *self.actions())}:
            raise UnknownAction(f"There is no action {name!r}.")
        seen = self._move(name, given, {"screenshot": screenshot, "frames": frames})
        with table.changed:
            if seen.status != Status.PLAYING:
                table.over.add(me)
            table.changed.notify_all()
        if not seen.ok or seen.turn is None or me in seen.turn or seen.status != Status.PLAYING:
            return self._with_news(seen)
        after = self._until_my_turn(screenshot=screenshot)
        text = seen.text if seen.text == after.text else f"{seen.text}\n\n{after.text}".strip()
        return self._with_news(
            replace(
                after,
                text=text,
                events=(*seen.events, *after.events),
                problems=(*seen.problems, *after.problems),
                frames=seen.frames,
            )
        )

    def _move(self, name: str, arguments: Mapping[str, Any], options: Mapping[str, Any]) -> Observation:
        """In rounds: everybody chooses, then all of it happens at once. The last to choose does it."""
        table, me = self._table, self._name
        with table.changed:
            table.results.pop(me, None)
            table.moves[me] = (name, arguments)
            table.changed.notify_all()
            end = time.monotonic() + table.patience
            while me in table.moves and me not in table.acting and not table.ready():
                if not table.changed.wait(max(0.0, end - time.monotonic())) and not table.acting:
                    break  # somebody takes too long, so the others go on without them
            if me in table.moves and not table.acting:
                moves = dict(table.moves)
                table.moves.clear()
                table.acting = frozenset(moves)
            else:
                moves = {}
        if moves:
            self._work(moves, options)
        with table.changed:
            table.changed.wait_for(lambda: me in table.results or me in table.uninformed)
            table.tell_failure(me)
            result = table.results.pop(me)
        if isinstance(result, BaseException):
            raise result
        return result

    def _work(self, moves: dict[str, Move], options: Mapping[str, Any]) -> None:
        table = self._table
        results: dict[str, Observation | BaseException] = {}
        failure: GameError | None = None
        try:
            results.update(self._act_all(moves, options))
        except GameError as error:
            failure = error
        except Exception as error:  # noqa: BLE001 - handed on to everybody whose move it was
            results.update(dict.fromkeys(moves, error))
        with table.changed:
            table.acting = frozenset()
            if failure is not None:
                table.fail(failure)
            table.results.update(results)
            table.changed.notify_all()

    def _until_my_turn(self, *, screenshot: bool) -> Observation:
        """Looks again whenever somebody has done something."""
        table, me = self._table, self._name
        end = time.monotonic() + table.patience
        while True:
            seen = self._look()
            with table.changed:
                table.tell_failure(me)
                if seen.status != Status.PLAYING:
                    table.over.add(me)
                    table.changed.notify_all()
                    break
                if seen.turn is None or me in seen.turn:
                    break
                missing = set(seen.turn) - table.here
                if missing and not set(seen.turn) & table.here:
                    table.over.add(me)
                    gone = _and(sorted(missing))
                    event = f"[tester] {gone} has left, and it is their turn, so the game cannot go on."
                    return replace(seen, status=Status.OVER, events=(*seen.events, event))
                left = end - time.monotonic()
                if left <= 0:
                    event = f"[tester] {_and(sorted(seen.turn))} takes very long. It is still their turn."
                    return replace(seen, events=(*seen.events, event))
                # Also from time to time without a word, for a game that changes by itself.
                table.changed.wait(min(left, 2.0))
        return self._look(screenshot=True) if screenshot else seen

    def _with_news(self, seen: Observation) -> Observation:
        with self._table.changed:
            news = self._table.news(self._name)
        return replace(seen, events=(*seen.events, *news), turn=None) if news or seen.turn else seen

    def close(self) -> None:
        """This player has stopped for good. The others go on if the game can."""
        table = self._table
        with table.changed:
            if self._name not in table.here:
                return
            table.here.discard(self._name)
            table.votes.discard(self._name)
            table.moves.pop(self._name, None)
            table.tell(
                self._name, f"[tester] {self._name} has stopped playing, which is no fault of the game."
            )
        self._end()


class SharedSeat(Seat):
    """A seat in one game that knows several players."""

    def __init__(self, table: Table, name: str, game: Game) -> None:
        super().__init__(table, name, game.info)
        self._game = game

    def actions(self, player: str | None = None) -> tuple[Action, ...]:
        return self._with_talk(self._game.actions(self._name))

    def _see(self, *, screenshot: bool = False) -> Observation:
        return self._game.observe(player=self._name, screenshot=screenshot)

    def _restart(self, seed: int | None) -> None:
        self._game.reset(seed)

    def _move(self, name: str, arguments: Mapping[str, Any], options: Mapping[str, Any]) -> Observation:
        seen = self._look()
        if seen.turn is None:
            return super()._move(name, arguments, options)
        # With turns there is nobody to wait for: the game itself refuses whoever is not in turn.
        try:
            return self._game.act(name, arguments, player=self._name, **options)
        except GameError as error:
            with self._table.changed:
                self._table.fail(error)
                self._table.uninformed.discard(self._name)
            raise

    def _act_all(self, moves: dict[str, Move], options: Mapping[str, Any]) -> dict[str, Observation]:
        if "together" in self._game.info.can and len(moves) > 1:
            return self._game.act_together(moves, screenshot=options["screenshot"])
        seen = {}
        for who, (name, given) in moves.items():
            seen[who] = self._game.act(name, given, player=who, **options)
        if len(moves) == 1:
            return seen
        # One after the other is not at once: everybody shall see the end of the round, not its middle.
        return {who: self._after_round(who, one, options) for who, one in seen.items()}

    def _after_round(self, who: str, seen: Observation, options: Mapping[str, Any]) -> Observation:
        end = self._game.observe(player=who, screenshot=options["screenshot"])
        if not seen.ok:
            return replace(end, ok=False, error=seen.error)
        events, problems = (*seen.events, *end.events), (*seen.problems, *end.problems)
        return replace(end, events=events, problems=problems, frames=seen.frames)

    def _end(self) -> None:
        if not self._table.here:
            self._game.close()


class ClientSeat(Seat):
    """A seat with a program of its own, which talks to the others through the game's server."""

    def __init__(self, table: Table, name: str, games: Mapping[str, Game], end: Callable[[], None]) -> None:
        super().__init__(table, name, games[name].info)
        self._games, self._game, self._after = games, games[name], end

    def actions(self, player: str | None = None) -> tuple[Action, ...]:
        return self._with_talk(self._game.actions())

    def _see(self, *, screenshot: bool = False) -> Observation:
        return self._game.observe(screenshot=screenshot)

    def _restart(self, seed: int | None) -> None:
        _at_once({name: lambda g=self._games[name]: g.reset(seed) for name in self._table.here})

    def _act_all(self, moves: dict[str, Move], options: Mapping[str, Any]) -> dict[str, Observation]:
        """Each program on its own clock, but all of them at the same moment, so that they meet."""

        def one(who: str, name: str, given: Mapping[str, Any]) -> Callable[[], Observation]:
            return lambda: self._games[who].act(name, given, **options)

        return _at_once({who: one(who, name, given) for who, (name, given) in moves.items()})

    def _end(self) -> None:
        """A person who has had enough leaves the game open, so the others do not play on with somebody gone."""
        if not self._table.here:
            for game in self._games.values():
                game.close()
            self._after()


def _at_once(tasks: Mapping[str, Callable[[], Observation]]) -> dict[str, Observation]:
    with ThreadPoolExecutor(len(tasks)) as pool:
        started = {name: pool.submit(task) for name, task in tasks.items()}
        return {name: task.result() for name, task in started.items()}


def _and(names: Sequence[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def share(
    game: Game, count: int | None = None, mode: Mode = "co-op", patience: float = PATIENCE
) -> list[Game]:
    """One seat for each player of a game that is running. The last seat to close ends the game."""
    names = game.info.players
    if len(names) < 2:
        raise PlaytesterError(
            f"{game.info.name} is a game for one player: it names no `players`",
            "name them, as PROTOCOL.md says under `Several players`, or set `server` and `players` in [game]",
        )
    if count not in (None, len(names)):
        raise PlaytesterError(
            f"{game.info.name} has {len(names)} players ({_and(names)}), and {count} agents are to play",
            f"give {len(names)} agents, or one that plays every seat",
        )
    table = Table(names, mode, patience)
    return [SharedSeat(table, name, game) for name in names]


def open_seats(
    source: Any = None,
    count: int | None = None,
    mode: Mode = "co-op",
    *,
    notice: Callable[[str], None] = print,
) -> list[Game]:
    """Start a game for several players. `source` is what `open_game` takes. Close every seat at the end."""
    from playtester.games import open_game
    from playtester.settings import Settings, load_settings

    if source is None or isinstance(source, str) or hasattr(source, "__fspath__"):
        source = load_settings(source)
    if isinstance(source, Settings) and source.game.server:
        return _open_clients(source, count, mode, notice)
    game = open_game(source, notice=notice)
    try:
        return share(game, count, mode)
    except BaseException:
        game.close()
        raise


def _open_clients(
    settings: Settings, count: int | None, mode: Mode, notice: Callable[[str], None]
) -> list[Game]:
    from playtester.games import open_game, open_server

    wanted = settings.game.players
    if count == 1:
        # Somebody alone in a game for several, as in `doctor` or in mode single.
        wanted = (wanted or ("player 1",))[:1]
    names = wanted or tuple(f"player {number}" for number in range(1, (count or 2) + 1))
    if count not in (None, len(names)):
        raise PlaytesterError(
            f"playtester.toml names {len(names)} players ({_and(names)}), and {count} agents are to play",
            "correct `players` under [game], or give as many agents",
        )
    server: Box = open_server(settings, notice)
    games: dict[str, Game] = {}

    def end() -> None:
        server.close()

    try:
        for number, name in enumerate(names, 1):
            env = {**settings.game.env, "PLAYTESTER_PLAYER": name, "PLAYTESTER_SEAT": str(number)}
            mine = replace(settings, game=replace(settings.game, env=env, prepare=()))
            games[name] = open_game(mine, notice=notice, beside=server)
            if server.exit_code is not None:
                raise GameCrashed(
                    "The game's server has ended.", log=server.log(), exit_code=server.exit_code
                )
        table = Table(names, mode)
        return [ClientSeat(table, name, games, end) for name in names]
    except BaseException:
        for game in games.values():
            game.close()
        end()
        raise
