"""`playtester run`: one or several players play the game, and a report says what it was like."""

from __future__ import annotations

import argparse
import dataclasses
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from playtester.agents import personas
from playtester.agents.answering import refuse_others
from playtester.agents.confirm import MOST_FAILURES, Confirmer, Replays
from playtester.agents.interface import JsonObject, Player, PlayerError, UsageError
from playtester.agents.personas import Persona
from playtester.agents.prices import (
    FREE,
    Estimate,
    Price,
    estimate,
    money,
    own_price,
    parse_price,
)
from playtester.agents.record import Recorder, label, new_folder, now
from playtester.agents.scripted import RandomPlayer, replay, script, write_moves
from playtester.agents.session import (
    DURING,
    FEELINGS,
    FEELINGS_EVERY,
    FEELINGS_WHEN,
    FINISH_TOOL,
    STOPPED,
    Limits,
    Session,
)
from playtester.commands.run import WAYS
from playtester.errors import PlaytesterError
from playtester.game import Game, GameError, GameInfo
from playtester.taste.reflect import REFLECT_EVERY

if TYPE_CHECKING:
    from playtester.report.build import Report
    from playtester.settings import Settings

MODES = ("single", "multi", "co-op")
SCALE = re.compile(r"[a-z][a-z_]{1,30}")
CLAUDE_FAMILY = re.compile(r"^(claude|opus|sonnet|haiku|fable)", re.IGNORECASE)


@dataclass(slots=True)
class Plan:
    """Everything that decides a run. The words are those of the command's flags."""

    agent: str
    players: Sequence[str] = (personas.DEFAULT,)
    agents: Sequence[str] = ()  # one for each player, instead of `agent`. One alone counts for all
    mode: str = "single"
    feelings: Sequence[str] = FEELINGS
    feelings_every: int = FEELINGS_EVERY
    feelings_when: str = DURING
    taste: bool = False  # the player also reflects aloud on the criteria of taste/criteria.py
    reflect_every: int = REFLECT_EVERY
    goal: str = ""  # what the player goes for. Empty: what the game asks for
    goal_name: str = ""  # in playtester.toml, if it has one there
    max_actions: int = 60
    max_minutes: float = 15.0
    max_cost: float = 1.0
    price: Price | None = None
    effort: str = ""
    allowed: Sequence[str] = ()  # the only models that may play. Empty: everybody
    ask: str = ""
    seed: int | None = None
    show_state: bool = False
    replay: bool = False  # the rule: everything is played again afterwards, and must come out the same
    parallel: int = 4
    out: Path | None = None
    root: Path = field(default_factory=Path)

    def check(self) -> None:
        for name, value, least in (
            ("max_actions", self.max_actions, 1),
            ("max_minutes", self.max_minutes, 0.01),
            ("parallel", self.parallel, 1),
            ("feelings_every", self.feelings_every, 1),
            ("reflect_every", self.reflect_every, 1),
        ):
            if value < least:
                raise UsageError(f"{name} must be more than 0")
        if not self.max_cost > 0:
            raise UsageError("max_cost must be more than 0", "to spend nothing, use --agent random")
        if not self.players:
            raise UsageError("a run needs at least one player")
        if self.mode not in MODES:
            raise UsageError(f"there is no mode {self.mode!r}", f"choose one of: {', '.join(MODES)}")
        if self.feelings_when not in FEELINGS_WHEN:
            raise UsageError(
                f"feelings_when cannot be {self.feelings_when!r}", f"choose: {' or '.join(FEELINGS_WHEN)}"
            )
        for name in self.feelings:
            if not SCALE.fullmatch(name) or name in FINISH_TOOL.schema["properties"]:
                raise UsageError(
                    f"{name!r} cannot be a feeling", "use one word in small letters, such as tension"
                )
        for agent, _ in self.lineup():
            refuse_others(agent, self.allowed, "agent")
        # The first two are always there, so that any two reports can be compared.
        self.feelings = tuple(dict.fromkeys((*FEELINGS, *self.feelings)))

    def lineup(self) -> list[tuple[str, str]]:
        """The agent and the kind of player for each seat."""
        agents, players = list(self.agents or (self.agent,)), list(self.players)
        count = max(len(agents), len(players))
        for given, what in ((agents, "agents"), (players, "players")):
            if len(given) not in (1, count):
                raise UsageError(
                    f"there are {count} seats and {len(given)} {what}", "name one for each, or one for all"
                )
        return list(zip(agents * (count // len(agents)), players * (count // len(players)), strict=True))


def seat(
    typed: str, *, seed: int, rude: bool, effort: str, price: Price | None, root: Path,
    allowed: Sequence[str] = (),
) -> Player:  # fmt: skip
    """The player behind a name such as `random` or `claude-haiku-5-5`."""
    prefix, colon, rest = typed.partition(":")
    if not typed:
        raise UsageError(
            f"who should play? Choose one with --agent, or as `model` in playtester.toml:\n  {WAYS}"
        )
    if typed == "random":
        return RandomPlayer(seed, rude)
    if colon and rest and prefix == "script":
        return script(root / rest)
    if colon and rest and prefix == "replay":
        return replay(rest, root)
    if colon and rest and prefix == "openai":
        from playtester.agents.openai import OpenAIPlayer

        player = OpenAIPlayer(rest, effort, price, allowed=allowed)
        if player.price is None:
            raise UsageError(
                f"we do not know what {rest} costs, so no limit on money could be kept",
                "give its price in dollars for a million tokens, in and out: --price 2.50/10. "
                "If it costs nothing: --price free",
            )
        return player
    name = rest if prefix == "claude" and colon else typed
    if (prefix == "claude" and colon and rest) or CLAUDE_FAMILY.match(typed):
        from playtester.agents.claude import ClaudePlayer

        return ClaudePlayer(name, effort, allowed=allowed)
    raise UsageError(
        f"there is no player {typed!r}. You can choose:\n  {WAYS}", f"perhaps: --agent openai:{typed}"
    )


def price_of(player: Player) -> Price | None:
    """None for a model whose price nobody told us. Players without a model cost nothing."""
    if player.kind != "model":
        return FREE
    price: Price | None = getattr(player, "price", None)
    return price


@dataclass(slots=True)
class Seated:
    id: str
    persona: Persona
    player: Player
    session: Session
    problem: PlayerError | None = None


class Opener:
    """Opens games, and hands on the one that is open already, since some take minutes to start."""

    def __init__(self, open_game: Callable[[], Game]) -> None:
        self._open = open_game
        self._lock = threading.Lock()
        self.spare: Game | None = None

    def open(self) -> Game:
        with self._lock:
            game, self.spare = self.spare, None
        return game if game is not None else self._open()


Say = Callable[[str], None]
Agree = Callable[[str], bool]


OpenSeats = Callable[[int], Sequence[Game]]


def offer(plan: Plan, open_game: Callable[[], Game]) -> tuple[str, Estimate | None]:
    """What a run may cost, in words and in dollars. None if the price is unknown. Spends nothing."""
    plan.check()
    people, players = _people(plan, 0)
    if not _paid(players):
        return "This costs nothing.", Estimate(0, 0)
    session = _first_look(plan, people[0], open_game, 0)
    session.close()
    return _offer(plan, players, session)


def _people(plan: Plan, seed: int) -> tuple[list[Persona], list[Player]]:
    people, players = [], []
    for number, (agent, kind) in enumerate(plan.lineup()):
        persona = personas.find(kind, plan.root)
        people.append(persona)
        rude = persona.name == "breaker"
        players.append(
            seat(
                agent,
                seed=seed + number,
                rude=rude,
                effort=plan.effort,
                price=plan.price,
                root=plan.root,
                allowed=plan.allowed,
            )
        )
    return people, players


def _paid(players: Sequence[Player]) -> list[Player]:
    return [p for p in players if (price := price_of(p)) is None or not price.free]


def play(
    plan: Plan, open_game: Callable[[], Game], *, say: Say = print, agree: Agree | None = None,
    open_seats: OpenSeats | None = None,
    replays: Replays | None = None, stopping: threading.Event | None = None,
) -> Report:  # fmt: skip
    """Plays and reports. `agree` is asked before money is spent; without it, nothing is asked.

    Every player gets a game of its own. With `open_seats`, all of them share one: it gets the number of
    players, and returns a `Game` for each seat, which shows and does what that seat can.
    With the rule `replay`, `replays` has opened these games: see `play_source`, which does that.
    Whoever sets `stopping` ends it from another thread as Ctrl+C does, and may close the games after that.
    Raises PlaytesterError only if there was no playtest at all.
    """
    plan.check()
    stopping = stopping or threading.Event()
    seed = plan.seed if plan.seed is not None else int.from_bytes(os.urandom(3), "big")
    people, players = _people(plan, seed)
    shared = list(open_seats(len(people))) if open_seats else []
    opener = Opener(open_game)
    # Before a folder is made or a model is asked, the game must start.
    open_first = (lambda: shared[0]) if shared else opener.open
    first = _first_look(plan, people[0], open_first, seed, reset=not shared)
    paid = _paid(players)
    try:
        if paid:
            text, _ = _offer(plan, players, first)
            if agree is not None and not agree(text):
                raise UsageError("nothing was played, and nothing was spent")
            if agree is None:
                say(text)
        folder = make_folder(plan)
    except BaseException:
        first.close()
        for game in shared:
            game.close()
        raise
    recorder = Recorder(folder)
    assert first.game is not None
    write_run(recorder, plan, first.game.info, seed, paid=bool(paid))
    can_seed = "seed" in first.game.info.can
    if not shared:
        opener.spare = first.game
    seats = []
    for number, (persona, player) in enumerate(zip(people, players, strict=True), 1):
        limits = Limits(
            plan.max_actions, plan.max_minutes, plan.max_cost / len(paid) if player in paid else None
        )
        thinks = player.kind == "model"
        name = f"{number}-{persona.name if thinks else label(player.kind)}"
        if shared:
            name = label(getattr(shared[number - 1], "seat", "") or name)
        session = Session(
            _always(shared[number - 1]) if shared else opener.open, recorder, name, persona, limits, seed,
            plan.ask, plan.show_state, feelings=tuple(plan.feelings) if thinks else (),
            feelings_every=plan.feelings_every, feelings_when=plan.feelings_when, shared=bool(shared),
            taste=plan.taste and thinks, reflect_every=plan.reflect_every, goal=plan.goal,
            stopping=stopping, guarded=thinks,
        )  # fmt: skip
        seats.append(Seated(name, persona, player, session))
        write_player(recorder, name, persona, player, plan.effort)
    interrupted = _all_play(seats, len(seats) if shared else min(plan.parallel, len(seats)), say, stopping)
    if replays is not None and not interrupted:
        # before a crash is tried again, which is no part of the play
        play_again(replays, recorder, say, stopping)
    if not interrupted and not shared:
        # What several players did together cannot be repeated by one of them.
        confirm([s.session for s in seats], opener.open, seed if can_seed else None, recorder, folder, say,
                stopping)  # fmt: skip
    interrupted = interrupted or stopping.is_set()
    recorder.write("done", interrupted=interrupted)

    from playtester.report.write import write_report

    report = write_report(folder)
    problems = [s.problem for s in seats if s.problem]
    if not interrupted and len(problems) == len(seats) and not any(s.session.actions for s in seats):
        say(f"\n{report.headline}\n\nReport: {report.path / 'report.html'}\n")
        raise problems[0]
    return report


def _actions(number: int) -> str:
    return f"{number} action{'s' * (number != 1)}"


def _always(game: Game) -> Callable[[], Game]:
    return lambda: game


def write_run(recorder: Recorder, plan: Plan, info: GameInfo, seed: int, *, paid: bool) -> None:
    recorder.write(
        "run", run=recorder.folder.name, began=now(), seed=seed, question=plan.ask, mode=plan.mode,
        feelings=list(plan.feelings), feelings_when=plan.feelings_when, taste=plan.taste, goal=plan.goal,
        goal_name=plan.goal_name,
        show_state=plan.show_state, actions=[a.name for a in info.actions], can=sorted(info.can),
        game={"name": info.name, "version": info.version, "engine": info.engine, "about": info.about},
        limits={"actions": plan.max_actions, "minutes": plan.max_minutes,
                "cost": plan.max_cost if paid else 0},
    )  # fmt: skip


def write_player(recorder: Recorder, name: str, persona: Persona, player: Player, effort: str = "") -> None:
    recorder.write(
        "player", name, persona=persona.name, title=persona.title, agent=player.name, kind=player.kind,
        effort=effort, blindness=persona.blindness,
    )  # fmt: skip


def write_end(session: Session, problem: PlayerError | None = None) -> None:
    session.recorder.write(
        "end", session.player, reason=session.over, actions=session.actions, status=session.status,
        problem=problem.message if problem else None, spent=dataclasses.asdict(session.spent),
    )  # fmt: skip


def make_folder(plan: Plan) -> Path:
    if plan.out is None:
        return new_folder(plan.root)
    folder = plan.root / plan.out
    if folder.exists() and any(folder.iterdir()):
        from playtester.agents.record import TRANSCRIPT

        if not (folder / TRANSCRIPT).exists():
            raise UsageError(f"{folder} is not empty, and holds no earlier report", "choose another --out")
        # An earlier report of ours. Only what a report consists of is replaced.
        for old in (
            *folder.glob("report.*"),
            *folder.glob("frames/*"),
            *folder.glob("bugs/*"),
            *folder.glob("taste.json"),
            *folder.glob("improvements.*"),
            folder / TRANSCRIPT,
        ):
            old.unlink()
    (folder / "frames").mkdir(parents=True, exist_ok=True)
    return folder


class _Nowhere(Recorder):
    """For the first look at the game, which is not a part of the playtest."""

    def __init__(self) -> None:
        super().__init__(Path())

    def write(self, kind: str, player: str | None = None, /, **facts: Any) -> None:
        return None

    def frame(self, data: bytes, media_type: str) -> str:
        return ""


def _first_look(
    plan: Plan, persona: Persona, open_game: Callable[[], Game], seed: int, *, reset: bool = True
) -> Session:
    limits = Limits(plan.max_actions, plan.max_minutes)
    session = Session(
        open_game,
        _Nowhere(),
        "first-look",
        persona,
        limits,
        seed,
        plan.ask,
        plan.show_state,
        taste=plan.taste,
        reflect_every=plan.reflect_every,
        goal=plan.goal,
    )
    try:
        session.start(reset=reset)
    except BaseException:
        session.close()
        raise
    return session


def _offer(plan: Plan, players: Sequence[Player], first: Session) -> tuple[str, Estimate | None]:
    paid = _paid(players)
    prices = [price_of(p) for p in paid]
    expected = None
    if None not in prices:
        expected = sum((estimate(first, p) for p in prices if p), Estimate(0, 0))
    names = ", ".join(dict.fromkeys(p.name for p in paid))
    who = f"{names} plays" if len(paid) == 1 else f"{len(paid)} players ({names}) play"
    each = "" if len(paid) == 1 else " each"
    lines = [f"{who} at most {_actions(plan.max_actions)} and {plan.max_minutes:g} minutes{each}."]
    if expected is not None:
        low, high = money(min(expected.low, plan.max_cost)), money(min(expected.high, plan.max_cost))
        lines.append(f"Estimated cost: {low} to {high}." if low != high else f"Estimated cost: about {high}.")
    else:
        lines.append("We do not know the price of this model, so there is no estimate.")
    lines.append(f"It stops at {money(plan.max_cost)} (--max-cost).")
    if any(type(p).__name__ == "ClaudePlayer" for p in paid):
        lines.append("With a Claude plan it counts toward the plan's limits, not in dollars.")
    return " ".join(lines), expected


def _all_play(seats: list[Seated], parallel: int, say: Say, stopping: threading.Event) -> bool:
    """True if the person stopped it. What was seen until then is still reported."""
    room = threading.Semaphore(parallel)
    threads = [threading.Thread(target=_one_plays, args=(s, room, say), daemon=True) for s in seats]
    try:
        for thread in threads:
            thread.start()
        while any(t.is_alive() for t in threads):
            if stopping.is_set():
                raise KeyboardInterrupt
            time.sleep(0.05)
    except KeyboardInterrupt:
        say("Stopping. The report covers what was played so far.")
        stopping.set()
        for s in seats:
            s.session.close()  # First, since `end` waits for an action that is still going on.
        for s in seats:
            s.session.end(STOPPED)
        for thread in threads:
            thread.join(5)
        return True
    return False


def _one_plays(seated: Seated, room: threading.Semaphore, say: Say) -> None:
    session, name = seated.session, seated.id
    with room:
        if session.stopping.is_set():
            session.end(STOPPED)
            write_end(session)
            return
        session.on_step = lambda line: say(f"{name}  {line}")
        try:
            session.start()
            session.recorder.write("told", name, text=session.prompt)
            seated.player.play(session)
        except PlayerError as error:
            if session.stopping.is_set():
                session.end(STOPPED)
                return
            seated.problem = error
            session.end(f"the player could not go on: {error.message}")
        except GameError as error:
            if session.stopping.is_set():
                session.end(STOPPED)
                return
            seated.problem = PlayerError(f"the game did not start: {error.message}", error.fix)
            session.recorder.write("no_start", name, message=error.message, log=error.log)
            session.end("the game did not start")
        except Exception as error:  # noqa: BLE001 - one player's bad luck must not end the others' session
            if session.stopping.is_set():
                session.end(STOPPED)
                return
            seated.problem = PlayerError(f"{type(error).__name__}: {error}")
            session.end(f"the tool failed: {type(error).__name__}: {error}")
        finally:
            session.end("finished")
            session.close()
            write_end(session, seated.problem)
            say(f"{name}  {session.over}, after {_actions(session.actions)}")


def play_again(replays: Replays, recorder: Recorder, say: Say, stopping: threading.Event) -> None:
    say("Playing the same actions again, without a model...")
    found = replays.check()
    if stopping.is_set():
        return  # The games were closed under it, which says nothing about them.
    recorder.write("replay", **found.to_json())
    say(f"Replay: {found}")


def confirm(
    sessions: list[Session],
    open_game: Callable[[], Game],
    seed: int | None,
    recorder: Recorder,
    folder: Path,
    say: Say,
    stopping: threading.Event,
) -> None:
    """Tries the crashes again, each kind of crash once."""
    seen: set[tuple[str, str, str]] = set()
    number = 0
    for session in sessions:
        for failure in session.failures:
            last = failure.steps[-1]["name"] if failure.steps else ""
            kind = (failure.kind, failure.message, last)
            if kind in seen or number >= MOST_FAILURES or not failure.steps:
                continue
            seen.add(kind)
            number += 1
            say(f"Trying the {failure.kind} of {session.player} again, without a model...")
            found = Confirmer(open_game, seed).check(failure)
            if stopping.is_set():
                return
            path = folder / "bugs" / f"{number}.txt"
            path.parent.mkdir(exist_ok=True)
            path.write_text(write_moves(found.steps), encoding="utf-8")
            recorder.write(
                "confirmed", session.player, step=failure.number, kind=failure.kind, tries=found.tries,
                happened=found.happened, steps=found.steps, shortened=found.shortened,
                file=f"bugs/{number}.txt", seed=seed,
            )  # fmt: skip


# The command line, and the same from Python


Watch = Callable[[Sequence[Game]], None]


def open_with(source: Any, watch: Watch = lambda games: None) -> Callable[[], Game]:
    """Opens the game for one player. `watch` is told of every game that was opened, and before that of none,
    so that it can raise an error if nothing may be opened any more."""
    from playtester.games import open_game
    from playtester.settings import Settings

    def check(name: str, names: Sequence[str]) -> None:
        if len(names) > 1:
            raise UsageError(
                f"{name or 'this'} is a game for {len(names)} players ({', '.join(names)}), "
                "so nobody can play it alone",
                "choose the mode co-op, or multi if they play against each other: --mode co-op, or in Python "
                'mode="co-op"',
            )

    def start() -> Game:
        watch([])
        if isinstance(source, Settings) and source.game.server:
            check(source.game.name, source.game.players or ("player 1", "player 2"))
        game = open_game(source)
        watch([game])
        try:
            check(game.info.name, game.info.players)
        except BaseException:
            game.close()
            raise
        return game

    return start


def play_source(
    plan: Plan,
    source: Any,
    *,
    say: Say = print,
    agree: Agree | None = None,
    watch: Watch = lambda games: None,
    stopping: threading.Event | None = None,
) -> Report:
    """`play` for whatever `open_game` takes, in the mode of the plan."""
    if plan.mode == "single":
        opener = open_with(source, watch)
        replays = Replays(opener) if plan.replay else None
        return play(plan, replays.open if replays else opener, say=say, agree=agree, replays=replays,
                    stopping=stopping)  # fmt: skip
    from playtester.games import open_game
    from playtester.settings import Settings
    from playtester.together import open_seats

    plan.check()
    agents = tuple(plan.agents or (plan.agent,))
    # One agent alone counts for every seat that the game has.
    count = max(len(agents), len(plan.players))
    watch([])
    seated = count if count > 1 else None
    mode: Literal["multi", "co-op"] = "multi" if plan.mode == "multi" else "co-op"
    replays = None
    if plan.replay:
        if isinstance(source, Settings) and source.game.server:
            raise UsageError(
                "a game with a server of its own cannot be replayed: the server goes on by its own clock",
                "leave the rule `replay` out",
            )
        from playtester.together import share

        replays = Replays(lambda: open_game(source))
        shared = replays.open()
        try:
            seats = share(shared, seated, mode)
        except BaseException:
            shared.close()
            raise
    else:
        seats = open_seats(source, seated, mode, notice=say)
    watch(seats)
    if count == 1:
        plan = dataclasses.replace(plan, agents=agents * len(seats))
    return play(plan, lambda: seats[0], say=say, agree=agree, open_seats=lambda _: seats, replays=replays,
                stopping=stopping)  # fmt: skip


def check_ready(settings: Settings) -> None:
    """Stops at once if something is missing that `doctor` knows of, instead of waiting for a game in vain."""
    from playtester.checks import Place, repository

    for need in repository.needs(Place(settings.root, settings)):
        if not need.ok and not need.optional:
            detail = f": {need.detail}" if need.detail else ""
            raise PlaytesterError(f"Missing: {need.name}{detail}", need.fix)


def plan_from(agent_settings: Any, root: Path, given: JsonObject) -> Plan:
    """What was said on the command line, then playtester.toml, then our own defaults."""
    price = own_price(list(agent_settings.price)) if agent_settings.price else None
    from_file: JsonObject = {
        "agent": agent_settings.model,
        "players": tuple(agent_settings.players),
        "max_actions": agent_settings.max_actions,
        "max_minutes": agent_settings.max_minutes,
        "max_cost": agent_settings.max_cost,
        "price": price,
        "effort": agent_settings.effort,
        "allowed": agent_settings.allowed,
        "ask": agent_settings.ask,
        "feelings": agent_settings.feelings,
        "feelings_every": agent_settings.feelings_every,
        "feelings_when": agent_settings.feelings_when,
        "taste": agent_settings.taste,
        "reflect_every": agent_settings.reflect_every,
        "show_state": agent_settings.show_state,
        "replay": agent_settings.replay,
        "parallel": agent_settings.parallel,
    }
    return Plan(**{**from_file, **{k: v for k, v in given.items() if v is not None}}, root=root)


def _for_goal(settings: Settings, goal: str | None) -> tuple[Settings, str, str]:
    """`Settings.for_goal`, also for a game in Python: only a program of its own has an environment."""
    chosen, text, name = settings.for_goal(goal or "")
    if chosen.game.env != settings.game.env and chosen.game.how == "python":
        from playtester.scheduler import as_program

        chosen = as_program(chosen)
    return chosen, text, name


def run(
    agent: str | Sequence[str] | None = None, *, game: Any = None, mode: str = "single",
    players: Sequence[str] | None = None,
    max_actions: int | None = None, max_minutes: float | None = None, max_cost: float | None = None,
    price: tuple[float, float] | None = None, effort: str | None = None, ask: str | None = None,
    seed: int | None = None, parallel: int | None = None, out: str | Path | None = None,
    feelings: Sequence[str] | None = None, feelings_every: int | None = None,
    feelings_when: str | None = None, replay: bool | None = None,
    taste: bool | None = None, reflect_every: int | None = None, goal: str | None = None,
) -> Report:  # fmt: skip
    """Has an agent play the game of playtester.toml, or `game`, and returns the report.

    `game` is what `open_game` takes: the path of a playtester.toml, or an object with reset, act and
    observe. With several players, give a function that makes such an object, so that each gets its own.
    With the mode `co-op` or `multi` they share one game, and `agent` may be a list with one for each seat.
    With `taste`, the player also reflects aloud on what the game is like to play, about every
    `reflect_every` actions. `goal` is what it goes for, or the name of a goal in
    playtester.toml.
    With `replay`, all actions are played again afterwards and must give the same game: see report.replay.
    """
    from playtester.settings import AgentSettings, load_settings

    agents = (agent,) if isinstance(agent, str) else tuple(agent or ())

    given: JsonObject = {
        "agent": agents[0] if agents else None, "agents": agents, "mode": mode,
        "players": tuple(players) if players else None, "max_actions": max_actions,
        "max_minutes": max_minutes, "max_cost": max_cost, "price": own_price(list(price)) if price else None,
        "effort": effort, "ask": ask, "seed": seed, "parallel": parallel, "out": Path(out) if out else None,
        "feelings": tuple(feelings) if feelings else None, "feelings_every": feelings_every,
        "feelings_when": feelings_when, "replay": replay,
        "taste": taste, "reflect_every": reflect_every, "goal": goal,
    }  # fmt: skip
    if game is None or isinstance(game, str | Path):
        settings = load_settings(game)
        settings, given["goal"], given["goal_name"] = _for_goal(settings, goal)
        check_ready(settings)
        plan = plan_from(settings.agent, settings.root, given)
        plan.seed = settings.game.seed if seed is None else seed
        return play_source(plan, settings, say=lambda _: None)
    plan = plan_from(AgentSettings(), Path(), given)
    if mode == "single" and len(plan.lineup()) > 1 and not callable(game):
        raise UsageError(
            "several players need a game each", "give the class, or a function that makes a game"
        )
    return play_source(plan, game, say=lambda _: None)


def _agree(args: argparse.Namespace) -> Agree:
    def agree(offer: str) -> bool:
        print(offer, flush=True)
        if args.yes:
            return True
        if not (sys.stdin and sys.stdin.isatty()):
            raise UsageError("nothing that costs money starts without a yes", "add --yes if you agree")
        return input("Go on? [y/N] ").strip().lower() in ("y", "yes")

    return agree


def command(args: argparse.Namespace) -> int:
    from playtester.settings import load_settings

    settings, goal, goal_name = _for_goal(load_settings(args.settings), args.goal)
    if args.container:
        settings = dataclasses.replace(
            settings, container=dataclasses.replace(settings.container, use="auto")
        )
    given: JsonObject = {
        "agent": args.agent[0] if args.agent else None, "agents": tuple(args.agent or ()), "mode": args.mode,
        "players": tuple(args.player) if args.player else None,
        "max_actions": args.max_actions, "max_minutes": args.max_minutes, "max_cost": args.max_cost,
        "price": parse_price(args.price) if args.price else None, "effort": args.effort, "ask": args.ask,
        "feelings_when": args.feelings_when, "replay": args.replay,
        "taste": args.taste, "reflect_every": args.reflect_every, "goal": goal, "goal_name": goal_name,
        "seed": args.seed, "parallel": args.parallel, "out": Path(args.out).absolute() if args.out else None,
    }  # fmt: skip
    check_ready(settings)
    plan = plan_from(settings.agent, settings.root, given)
    if plan.seed is None:
        plan.seed = settings.game.seed
    if args.estimate:
        if plan.mode != "single":
            raise UsageError(
                "there is no estimate for a shared game yet", "leave --estimate out: it asks before it spends"
            )
        print(offer(plan, open_with(settings))[0])
        return 0
    report = play_source(plan, settings, say=lambda line: print(line, flush=True), agree=_agree(args))
    print(f"\n{report.headline}\n")
    print(f"Report: {report.path / 'report.html'}")
    if not report.data["complete"]:
        return (
            130  # Ctrl+C, as every shell has it. What was broken off must not look like a finished playtest.
        )
    return 1 if report.crashed or report.differs else 0
