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
from typing import TYPE_CHECKING, Any

from playtester.agents import personas
from playtester.agents.confirm import MOST_FAILURES, Confirmer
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
from playtester.agents.session import Limits, Session
from playtester.game import Game, GameError, GameInfo

if TYPE_CHECKING:
    from playtester.report.build import Report

CLAUDE_FAMILY = re.compile(r"^(claude|opus|sonnet|haiku|fable)", re.IGNORECASE)
WAYS = (
    "random                 presses buttons at random: free, no account\n"
    "  claude-haiku-5-5       a Claude model, with your login or ANTHROPIC_API_KEY\n"
    "  openai:<name>          OpenAI, or any server that speaks its API (OPENAI_BASE_URL)\n"
    "  script:<file>          the actions in a file, one on each line\n"
    "  replay:<run>           the actions of an earlier run, such as replay:last"
)


@dataclass(slots=True)
class Plan:
    """Everything that decides a run. The words are those of the command's flags."""

    agent: str
    players: Sequence[str] = (personas.DEFAULT,)
    max_actions: int = 60
    max_minutes: float = 15.0
    max_cost: float = 1.0
    price: Price | None = None
    effort: str = ""
    ask: str = ""
    seed: int | None = None
    show_state: bool = False
    parallel: int = 4
    out: Path | None = None
    root: Path = field(default_factory=Path)

    def check(self) -> None:
        for name, value, least in (
            ("max_actions", self.max_actions, 1),
            ("max_minutes", self.max_minutes, 0.01),
            ("parallel", self.parallel, 1),
        ):
            if value < least:
                raise UsageError(f"{name} must be more than 0")
        if not self.max_cost > 0:
            raise UsageError("max_cost must be more than 0", "to spend nothing, use --agent random")
        if not self.players:
            raise UsageError("a run needs at least one player")


def seat(typed: str, *, seed: int, rude: bool, effort: str, price: Price | None, root: Path) -> Player:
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

        player = OpenAIPlayer(rest, effort, price)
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

        return ClaudePlayer(name, effort)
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


def play(
    plan: Plan, open_game: Callable[[], Game], *, say: Say = print, agree: Agree | None = None
) -> Report:
    """Plays and reports. `agree` is asked before money is spent; without it, nothing is asked.

    Raises PlaytesterError only if there was no playtest at all.
    """
    plan.check()
    people = [personas.find(name, plan.root) for name in plan.players]
    seed = plan.seed if plan.seed is not None else int.from_bytes(os.urandom(3), "big")
    players = [
        seat(
            plan.agent,
            seed=seed + n,
            rude=p.name == "breaker",
            effort=plan.effort,
            price=plan.price,
            root=plan.root,
        )
        for n, p in enumerate(people)
    ]
    # Before a folder is made or a model is asked, the game must start.
    opener = Opener(open_game)
    open_game = opener.open
    first = _first_look(plan, people[0], open_game, seed)
    prices = [price_of(p) for p in players]
    paid = [p for p in prices if p is None or not p.free]
    if paid:
        expected = sum((estimate(first, p) for p in paid if p), Estimate(0, 0))
        text = _offer(plan, players[0], len(people), expected, known=None not in paid)
        if agree is not None and not agree(text):
            first.close()
            raise UsageError("nothing was played, and nothing was spent")
        if agree is None:
            say(text)

    try:
        folder = make_folder(plan)
    except BaseException:
        first.close()
        raise
    recorder = Recorder(folder)
    limits = Limits(plan.max_actions, plan.max_minutes, plan.max_cost / len(people) if paid else None)
    assert first.game is not None
    can_seed = "seed" in first.game.info.can
    opener.spare = first.game
    write_run(recorder, plan, first.game.info, seed, paid=bool(paid))
    seats = []
    for number, (persona, player) in enumerate(zip(people, players, strict=True), 1):
        name = f"{number}-{persona.name}" if player.kind == "model" else f"{number}-{label(player.kind)}"
        session = Session(open_game, recorder, name, persona, limits, seed, plan.ask, plan.show_state)
        seats.append(Seated(name, persona, player, session))
        write_player(recorder, name, persona, player, plan.effort)
    interrupted = _all_play(seats, min(plan.parallel, len(seats)), say)
    if not interrupted:
        confirm([s.session for s in seats], open_game, seed if can_seed else None, recorder, folder, say)
    recorder.write("done", interrupted=interrupted)

    from playtester.report.write import write_report

    report = write_report(folder)
    problems = [s.problem for s in seats if s.problem]
    if len(problems) == len(seats) and not any(s.session.actions for s in seats):
        raise problems[0]
    return report


def write_run(recorder: Recorder, plan: Plan, info: GameInfo, seed: int, *, paid: bool) -> None:
    recorder.write(
        "run", run=recorder.folder.name, began=now(), seed=seed, question=plan.ask,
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


def _first_look(plan: Plan, persona: Persona, open_game: Callable[[], Game], seed: int) -> Session:
    limits = Limits(plan.max_actions, plan.max_minutes)
    session = Session(open_game, _Nowhere(), "first-look", persona, limits, seed, plan.ask, plan.show_state)
    try:
        session.start()
    except BaseException:
        session.close()
        raise
    return session


def _offer(plan: Plan, player: Player, count: int, expected: Estimate, *, known: bool) -> str:
    who = f"{player.name} plays" if count == 1 else f"{count} players, each {player.name}, play"
    each = "" if count == 1 else " each"
    lines = [f"{who} at most {plan.max_actions} actions and {plan.max_minutes:g} minutes{each}."]
    if known:
        low, high = money(min(expected.low, plan.max_cost)), money(min(expected.high, plan.max_cost))
        lines.append(f"Estimated cost: {low} to {high}." if low != high else f"Estimated cost: about {high}.")
    else:
        lines.append("We do not know the price of this model, so there is no estimate.")
    lines.append(f"It stops at {money(plan.max_cost)} (--max-cost).")
    if type(player).__name__ == "ClaudePlayer":
        lines.append("With a Claude plan it counts toward the plan's limits, not in dollars.")
    return " ".join(lines)


def _all_play(seats: list[Seated], parallel: int, say: Say) -> bool:
    """True if the person stopped it. What was seen until then is still reported."""
    room = threading.Semaphore(parallel)
    threads = [threading.Thread(target=_one_plays, args=(s, room, say), daemon=True) for s in seats]
    try:
        for thread in threads:
            thread.start()
        while any(t.is_alive() for t in threads):
            time.sleep(0.05)
    except KeyboardInterrupt:
        say("Stopping. The report covers what was played so far.")
        for s in seats:
            s.session.end("stopped by the person who started it")
        for s in seats:
            s.session.close()
        for thread in threads:
            thread.join(5)
        return True
    return False


def _one_plays(seated: Seated, room: threading.Semaphore, say: Say) -> None:
    session, name = seated.session, seated.id
    with room:
        if session.over:
            return
        session.on_step = lambda line: say(f"{name}  {line}")
        try:
            session.start()
            session.recorder.write("told", name, text=session.prompt)
            seated.player.play(session)
        except PlayerError as error:
            seated.problem = error
            session.end(f"the player could not go on: {error.message}")
        except GameError as error:
            seated.problem = PlayerError(f"the game did not start: {error.message}", error.fix)
            session.recorder.write("no_start", name, message=error.message, log=error.log)
            session.end("the game did not start")
        except Exception as error:  # noqa: BLE001 - one player's bad luck must not end the others' session
            seated.problem = PlayerError(f"{type(error).__name__}: {error}")
            session.end(f"the tool failed: {type(error).__name__}: {error}")
        finally:
            session.end("finished")
            session.close()
            write_end(session, seated.problem)
            say(f"{name}  {session.over}, after {session.actions} actions")


def confirm(
    sessions: list[Session],
    open_game: Callable[[], Game],
    seed: int | None,
    recorder: Recorder,
    folder: Path,
    say: Say,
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
            path = folder / "bugs" / f"{number}.txt"
            path.parent.mkdir(exist_ok=True)
            path.write_text(write_moves(found.steps), encoding="utf-8")
            recorder.write(
                "confirmed", session.player, step=failure.number, kind=failure.kind, tries=found.tries,
                happened=found.happened, steps=found.steps, shortened=found.shortened,
                file=f"bugs/{number}.txt", seed=seed,
            )  # fmt: skip


# The command line, and the same from Python


def open_with(source: Any) -> Callable[[], Game]:
    from playtester.games import open_game

    return lambda: open_game(source)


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
        "ask": agent_settings.ask,
        "show_state": agent_settings.show_state,
        "parallel": agent_settings.parallel,
    }
    return Plan(**{**from_file, **{k: v for k, v in given.items() if v is not None}}, root=root)


def run(
    agent: str | None = None, *, game: Any = None, players: Sequence[str] | None = None,
    max_actions: int | None = None, max_minutes: float | None = None, max_cost: float | None = None,
    price: tuple[float, float] | None = None, effort: str | None = None, ask: str | None = None,
    seed: int | None = None, parallel: int | None = None, out: str | Path | None = None,
) -> Report:  # fmt: skip
    """Has an agent play the game of playtester.toml, or `game`, and returns the report.

    `game` is what `open_game` takes: the path of a playtester.toml, or an object with reset, act and
    observe. With several players, give a function that makes such an object, so that each gets its own.
    """
    from playtester.settings import AgentSettings, load_settings

    given: JsonObject = {
        "agent": agent, "players": tuple(players) if players else None, "max_actions": max_actions,
        "max_minutes": max_minutes, "max_cost": max_cost, "price": own_price(list(price)) if price else None,
        "effort": effort, "ask": ask, "seed": seed, "parallel": parallel, "out": Path(out) if out else None,
    }  # fmt: skip
    if game is None or isinstance(game, str | Path):
        settings = load_settings(game)
        plan = plan_from(settings.agent, settings.root, given)
        plan.seed = settings.game.seed if seed is None else seed
        return play(plan, open_with(settings), say=lambda _: None)
    plan = plan_from(AgentSettings(), Path(), given)
    if len(plan.players) > 1 and not callable(game):
        raise UsageError(
            "several players need a game each", "give the class, or a function that makes a game"
        )
    return play(plan, open_with(game), say=lambda _: None)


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

    settings = load_settings(args.settings)
    if args.container:
        settings = dataclasses.replace(
            settings, container=dataclasses.replace(settings.container, use="auto")
        )
    given: JsonObject = {
        "agent": args.agent, "players": tuple(args.player) if args.player else None,
        "max_actions": args.max_actions, "max_minutes": args.max_minutes, "max_cost": args.max_cost,
        "price": parse_price(args.price) if args.price else None, "effort": args.effort, "ask": args.ask,
        "seed": args.seed, "parallel": args.parallel, "out": Path(args.out).absolute() if args.out else None,
    }  # fmt: skip
    plan = plan_from(settings.agent, settings.root, given)
    if plan.seed is None:
        plan.seed = settings.game.seed
    open_game = open_with(settings)
    if args.estimate:
        print(_estimate_only(plan, open_game))
        return 0
    report = play(plan, open_game, say=lambda line: print(line, flush=True), agree=_agree(args))
    print(f"\n{report.headline}\n")
    print(f"Report: {report.path / 'report.html'}")
    return 1 if report.crashed else 0


def _estimate_only(plan: Plan, open_game: Callable[[], Game]) -> str:
    plan.check()
    people = [personas.find(name, plan.root) for name in plan.players]
    player = seat(plan.agent, seed=0, rude=False, effort=plan.effort, price=plan.price, root=plan.root)
    price = price_of(player)
    if price is not None and price.free:
        return f"{player.name} costs nothing."
    session = _first_look(plan, people[0], open_game, 0)
    session.close()
    expected = sum((estimate(session, price) for _ in people if price), Estimate(0, 0))
    return _offer(plan, player, len(people), expected, known=price is not None)


def add_command(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    kinds = ", ".join(personas.names())
    parser = commands.add_parser(
        "run", help="have an agent play your game, and write a report",
        description="Has an agent play your game, and writes a report. Who can play:\n  " + WAYS,
        epilog="Without flags, everything comes from playtester.toml. "
        "Ends with 0 if the playtest was made, 1 if the game crashed or hung, 2 if it could not be made.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )  # fmt: skip
    add = parser.add_argument
    add("--agent", "--model", metavar="WHO", help="who plays: see above")
    add("--player", action="append", metavar="KIND", help=f"what the player is like: {kinds}, or your own "
        ".md or .txt file. Repeat it for several players")  # fmt: skip
    add("--ask", metavar="QUESTION", help="what you want to know. The report answers it first")
    add("--max-actions", type=int, metavar="N", help="for each player (60)")
    add("--max-minutes", type=float, metavar="N", help="for each player (15)")
    add("--max-cost", type=float, metavar="DOLLARS", help="for the whole run (1.00)")
    add(
        "--price",
        metavar="IN/OUT",
        help="dollars for a million tokens, for a model whose price we do not know",
    )
    add("--effort", metavar="LEVEL", help="how hard the model thinks, if it can choose: low, medium, high")
    add("--seed", type=int, metavar="N", help="the same game again, if the game can do that")
    add("--parallel", type=int, metavar="N", help="how many play at the same time (4)")
    add("--out", metavar="FOLDER", help="where the report goes, instead of .playtester/runs/")
    add("--container", action="store_true", help="run the game in a container")
    add("--estimate", action="store_true", help="say what it may cost, and stop")
    add("--yes", "-y", action="store_true", help="agree to the cost without being asked")
    add("--settings", metavar="FILE", help="another playtester.toml")
    parser.set_defaults(run=command)
