"""`schedule`: many playtests of one or several games, some at the same time, within one limit on money.

    from playtester import Playtest, schedule

    results = schedule([
        Playtest("games/sheep"),                                    # a folder with playtester.toml
        Playtest("games/duel", mode="multi", agents=["claude-haiku-5-5", "random"]),
        Playtest(Raft, mode="co-op", agents=["random", "random"], runs=3),      # a class in Python
    ], parallel=4, max_cost=2.0, on_done=print)
    for result in results:
        print(result.name, result.status, result.enjoyment, result.confusion, result.path)

One playtest that fails never stops the others: it comes back as a result with `error`.
"""

from __future__ import annotations

import dataclasses
import difflib
import queue
import re
import threading
import time
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import Future, wait
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, get_args, overload

from playtester.agents.record import label
from playtester.changes import Versions
from playtester.ending import closes_games_on_sigterm
from playtester.errors import PlaytesterError
from playtester.games import as_program
from playtester.gates import GatesError, read_gates
from playtester.history import Kept, keep, read
from playtester.settings import AgentSettings, GameSettings, Settings, load_settings

if TYPE_CHECKING:
    from playtester.agents.run import Plan
    from playtester.game import Game
    from playtester.report.build import Report

Mode = Literal["single", "multi", "co-op"]
MODES: tuple[Mode, ...] = get_args(Mode)
# These players use no model, so they cost nothing.
FREE_AGENTS = ("random", "idle", "script:", "replay:")
IN_PYTHON = re.compile(r"[A-Za-z_][\w.]*:[A-Za-z_][\w.]*")
ALL = "all"
RULES = ("taste", "replay")  # true, false, or as in playtester.toml
STOP_SEC = 10  # to let the players come to an end
NOT_BEGUN = "not begun: the schedule was stopped"
LEAST_MONEY = 0.01  # dollars. With less, a paid playtest would end before it began


class ScheduleError(PlaytesterError):
    """The schedule itself is wrong, so nothing was played."""


@dataclass(frozen=True, kw_only=True)
class _Words:
    """What a playtest may say beside its game. None means: as in playtester.toml, or else the default."""

    mode: Mode = "single"
    agents: Sequence[str] | str = ()
    """Who plays: one for each seat, or one for all. In mode single, each plays a game of its own."""
    players: Sequence[str] | str = ()
    """What the players are like: first-timer, completionist, breaker, impatient, colour-blind or a file."""
    runs: int = 1
    max_actions: int | None = None
    max_minutes: float | None = None
    max_cost: float | None = None
    """Dollars for one run of this playtest."""
    ask: str | None = None
    seed: int | None = None
    """For the first run. The next ones count up from it, so that they differ."""
    feelings: Sequence[str] | str = ()
    """More scales than enjoyment and confusion, which are always there, such as tension."""
    feelings_every: int | None = None
    """How many actions lie between two questions about enjoyment and confusion."""
    feelings_when: Literal["during", "after"] | None = None
    """during: asked part-way. after: only once the play is over, so that nothing interrupts it."""
    taste: bool | None = None
    """The player also reflects aloud on what the game is like to play, while it goes for the goal."""
    reflect_every: int | None = None
    """With taste: how many actions lie between two questions."""
    goal: str | None = None
    """What the player goes for, instead of what the game asks for. Or a goal's name in playtester.toml,
    or "all" for each goal that has a name there."""
    replay: bool | None = None
    """A rule: all actions are played again afterwards and must give the same game."""
    container: bool = False
    name: str = ""
    labels: Mapping[str, str] = field(default_factory=dict)
    """Words of your own, such as a build or a level. They stay with a result that is kept."""
    watch: Sequence[str] | str = ()
    """The files that this playtest depends on, instead of the game's whole folder: see
    playtester/changes.py."""
    gates: Mapping[str, Any] = field(default_factory=dict)
    """What must be true of its results before it counts as ready: see playtester/gates.py."""


@dataclass(frozen=True)
class Playtest(_Words):
    """One game and who plays it. `game` is a folder with playtester.toml, a class or an object in Python."""

    game: Any

    @property
    def seats(self) -> tuple[str, ...]:
        return _tuple(self.agents)


@dataclass(frozen=True)
class Result:
    """What came of one run. Without a playtest, `error` says why and `report` is None."""

    playtest: Playtest
    name: str
    mode: Mode
    agents: tuple[str, ...]
    run: int = 1
    report: Report | None = None
    error: str = ""
    seconds: float = 0.0
    kept: Kept | None = None
    """With `only_changed`: the earlier result that still stands. Nothing was played now."""

    @property
    def ok(self) -> bool:
        """The playtest was made to its end, and the game stood it: no crash, and no replay that differs."""
        if self.kept is not None:
            return not any(one["kind"] in ("crash", "hang") for one in self.kept.findings)
        report = self.report
        return (
            report is not None
            and not self.crashed
            and not report.differs
            and not (self.problems or self.stopped)
        )

    @property
    def stopped(self) -> bool:
        """Somebody broke it off while it was played. The report covers what was played until then."""
        return self.report is not None and not self.report.data.get("complete", True)

    @property
    def errors(self) -> list[str]:
        """What went wrong in the game itself, each kind once. In a test: `assert not result.errors`."""
        return self.report.errors if self.report is not None else []

    @property
    def problems(self) -> list[str]:
        """Why a player could not play on, such as a login that ended. That is not the game's fault."""
        players = self.report.data.get("players", ()) if self.report is not None else ()
        return [f"{one['id']}: {one['problem']}" for one in players if one.get("problem")]

    @property
    def answered_by(self) -> list[str]:
        """The models that really played, as their server names them. Empty if it did not say."""
        players = self.report.data.get("players", ()) if self.report is not None else ()
        return list(dict.fromkeys(model for one in players for model in one.get("answered_by", ())))

    @property
    def crashed(self) -> bool:
        return self.report is not None and self.report.crashed

    @property
    def status(self) -> str:
        """won, lost, over or playing: the best that a player reached. `failed` without a playtest,
        and `not begun` if the schedule was stopped before its turn. `unchanged` if an earlier result
        stands, which is then in `kept`."""
        if self.kept is not None:
            return "unchanged"
        if self.report is None:
            return "not begun" if self.error == NOT_BEGUN else "failed"
        return self.report.status

    @property
    def replay(self) -> str:
        """`confirmed`, `differs at action 7: state`, `not checked: why`, or empty without that rule."""
        return self.report.replay if self.report is not None else ""

    @property
    def path(self) -> Path | None:
        """The folder with report.html, report.md and report.json."""
        return self.report.path if self.report is not None else None

    @property
    def cost(self) -> float | None:
        """Dollars. None if nobody knows."""
        return self.report.data.get("cost") if self.report is not None else 0.0

    @property
    def feelings(self) -> list[dict[str, Any]]:
        """What the players said about themselves while they played, in the order in which they said it."""
        return self.report.feelings if self.report is not None else []

    @property
    def enjoyment(self) -> float | None:
        """From 0 to 1, the mean over the session. None if nobody said it, as with random players."""
        return self.report.enjoyment if self.report is not None else None

    @property
    def confusion(self) -> float | None:
        return self.report.confusion if self.report is not None else None

    def __str__(self) -> str:
        who = " + ".join(self.agents) or "nobody"
        start = f"{self.name}  [{self.mode}, {who}]"
        if self.kept is not None:
            return f"{start}  unchanged since {self.kept.began[:10]}, not played again: {self.kept.status}"
        if self.report is None:
            return f"{start}  {self.error if self.error == NOT_BEGUN else f'FAILED: {self.error}'}"
        means = {"enjoyment": self.enjoyment, "confusion": self.confusion}
        felt = [f"{name} {value:.2f}" for name, value in means.items() if value is not None]
        number = self.report.actions
        status = "CRASHED" if self.crashed else self.status
        words = [f"{number} action{'s' * (number != 1)}", *felt]
        if self.stopped:
            words.insert(0, "STOPPED")
        if not self.stopped or status != "playing":
            words.insert(0, status)
        if self.replay:
            words.append(f"replay {self.replay}")
        if count := len(self.errors):
            words.append(f"{count} kind{'s' * (count > 1)} of error in the game")
        cut = f"  CUT SHORT: {'; '.join(self.problems)}" if self.problems else ""
        return f"{start}  {', '.join(words)}  {self.path}{cut}"


@dataclass(frozen=True)
class _Job:
    """One run, with everything decided that can be decided before it starts."""

    playtest: Playtest
    name: str
    agents: tuple[str, ...]
    run: int
    settings: Settings | None
    source: Any
    plan: Plan | None = None
    error: str = ""
    version: str = ""
    kept: Kept | None = None

    @property
    def paid(self) -> bool:
        return any(not agent.startswith(FREE_AGENTS) for agent in self.agents)

    def result(self, **more: Any) -> Result:
        return Result(self.playtest, self.name, self.playtest.mode, self.agents, self.run, **more)


def _tuple(words: Sequence[str] | str) -> tuple[str, ...]:
    return (words,) if isinstance(words, str) else tuple(words)


def _say(error: BaseException) -> str:
    if isinstance(error, PlaytesterError):
        log = str(getattr(error, "log", "") or "").strip()
        last = f" Its last line was: {log.splitlines()[-1]}" if log else ""
        return f"{error.message}{last}" + (f" Fix: {error.fix}" if error.fix else "")
    return f"{type(error).__name__}: {error}"


def _source(game: Any, folder: Path) -> tuple[Settings | None, Any]:
    """The settings of a game that has some, and what `open_game` gets."""
    if isinstance(game, Settings):
        settings = game
    elif isinstance(game, str | Path):
        path = folder / Path(game).expanduser()
        if not path.exists() and IN_PYTHON.fullmatch(str(game)):
            settings = Settings(folder.resolve(), GameSettings(python=str(game)))
        else:
            settings = load_settings(path)
    else:
        return None, game
    return settings, settings


def _plan(
    playtest: Playtest, settings: Settings | None, folder: Path, agents: tuple[str, ...], run: int
) -> Plan:
    from playtester.agents.run import plan_from

    seed = playtest.seed if playtest.seed is not None or settings is None else settings.game.seed
    given: dict[str, Any] = {
        "agent": agents[0],
        "agents": agents,
        "mode": playtest.mode,
        "players": _tuple(playtest.players) or None,
        "max_actions": playtest.max_actions,
        "max_minutes": playtest.max_minutes,
        "max_cost": playtest.max_cost,
        "ask": playtest.ask,
        "seed": None if seed is None else seed + run - 1,
        "feelings": _tuple(playtest.feelings) or None,
        "feelings_every": playtest.feelings_every,
        "feelings_when": playtest.feelings_when,
        "taste": playtest.taste,
        "reflect_every": playtest.reflect_every,
        "replay": playtest.replay,
    }
    root = settings.root if settings is not None else folder.resolve()
    return plan_from(settings.agent if settings is not None else AgentSettings(), root, given)


def _name_of(playtest: Playtest, settings: Settings | None) -> str:
    if playtest.name:
        return playtest.name
    if settings is not None:
        python = isinstance(playtest.game, str) and IN_PYTHON.fullmatch(playtest.game)
        return settings.game.name or (playtest.game if python else settings.root.name)
    game = playtest.game
    return str(getattr(game, "name", "") or getattr(game, "__name__", "") or type(game).__name__)


def each_goal(playtest: Playtest, folder: Path) -> list[Playtest]:
    """With the goal "all", one playtest for each goal that has a name. Otherwise only this one."""
    names: list[str] = []
    if playtest.goal == ALL:
        with suppress(Exception):  # `_jobs_of` meets the same error, and says it
            settings, _ = _source(playtest.game, folder)
            names = list(settings.named_goals) if settings is not None else []
    if not names or ALL in names:
        return [playtest]
    return [dataclasses.replace(playtest, goal=name) for name in names]


def _jobs(playtest: Playtest, folder: Path) -> list[_Job]:
    return [job for one in each_goal(playtest, folder) for job in _jobs_of(one, folder)]


def _jobs_of(playtest: Playtest, folder: Path) -> list[_Job]:
    """One for each run, and in mode single one for each agent too."""
    given = playtest.seats
    try:
        settings, source = _source(playtest.game, folder)
        goal, goal_name = playtest.goal, ""
        if settings is not None and goal:
            settings, goal, goal_name = settings.for_goal(goal)
        if settings is not None:
            # Two folders may both have a module `playtester_game`.
            settings = source = as_program(settings)
        if playtest.container:
            if settings is None:
                raise ScheduleError("A Python object cannot run in a container.", "Give its folder instead.")
            box = dataclasses.replace(settings.container, use="auto")
            settings = source = dataclasses.replace(settings, container=box)
        seats = given or ((settings.agent.model,) if settings is not None and settings.agent.model else ())
        if not seats:
            raise ScheduleError("Nobody was chosen to play.", 'Say it, such as agents=["random"].')
        each = [(seat,) for seat in seats] if playtest.mode == "single" else [seats]
        name = _name_of(playtest, settings)
        if goal_name:
            name = f"{name}, {goal_name}"  # each has results of its own

        def job(agents: tuple[str, ...], run: int) -> _Job:
            plan = _plan(playtest, settings, folder, agents, run)
            plan.goal, plan.goal_name = goal or "", goal_name
            return _Job(playtest, name, agents, run, settings, source, plan)

        return [job(agents, run) for run in range(1, playtest.runs + 1) for agents in each]
    except Exception as error:  # noqa: BLE001 - one wrong playtest must not stop the others
        name = playtest.name or str(getattr(playtest.game, "__name__", playtest.game))
        count = max(1, len(given)) if playtest.mode == "single" else 1
        return [
            _Job(playtest, name, given[n : n + 1] if count > 1 else given, run, None, None, error=_say(error))
            for run in range(1, playtest.runs + 1)
            for n in range(count)
        ]


def version_of(playtest: Playtest, settings: Settings | None, folder: Path, versions: Versions,
               history: Path) -> str:  # fmt: skip
    """The files and the settings that a player can notice. Empty for an object in Python."""
    if settings is None:
        return ""
    ours = ("name", "game", "agents", "runs", "seed", "max_cost", "labels", "watch", "gates")
    words = {one.name: getattr(playtest, one.name) for one in dataclasses.fields(playtest)}
    asked = dataclasses.asdict(settings.agent)
    goal = settings.named_goals.get(playtest.goal or "")
    unseen = ("max_cost", "seed", "solution", "idle")
    words = {
        **{key: value for key, value in words.items() if key not in ours},
        "game": playtest.game if IN_PYTHON.fullmatch(str(playtest.game)) else "",
        # It stands in playtester.toml, which `watch` may leave out.
        "named goal": {k: v for k, v in dataclasses.asdict(goal).items() if k not in unseen}
        if goal
        else None,
        "agent": {key: value for key, value in asked.items() if key not in ("model", "max_cost")},
    }
    return versions.of(_tuple(playtest.watch), settings.root, [history], words)


def _all_jobs(
    playtests: Iterable[Playtest], folder: Path, history: Path | None, *, only_changed: bool
) -> list[_Job]:
    """All runs. With a history, each knows its version, and with `only_changed` the result that it has."""
    versions = Versions(folder)
    out: list[_Job] = []
    for one in (each for playtest in playtests for each in each_goal(playtest, folder)):
        jobs = _jobs_of(one, folder)
        if history is None or jobs[0].error:
            out += jobs
            continue
        version = version_of(one, jobs[0].settings, folder, versions, history)
        there = read(history, jobs[0].name) if only_changed and version else []
        there = [kept for kept in there if kept.whole and kept.version == version]
        for job in jobs:
            seed = job.plan.seed if job.plan is not None else None
            fits = [k for k in there if k.agents == job.agents and (seed is None or k.seed == seed)]
            if fits:
                there.remove(fits[0])
            out.append(dataclasses.replace(job, version=version, kept=fits[0] if fits else None))
    return out


def seats_of(playtest: Playtest, folder: Path) -> tuple[str, set[tuple[str, ...]], str]:
    """Its name, who sits together in each of its runs, and why it cannot be played, if it cannot."""
    jobs = _jobs(playtest, folder)
    return jobs[0].name, {job.agents for job in jobs}, jobs[0].error


def version_now(playtest: Playtest, folder: Path, history: Path) -> str:
    """Of the game as it is on the disk. Empty if nobody can tell."""
    return _all_jobs([playtest], folder, history, only_changed=False)[0].version


def _check(playtests: Sequence[Playtest], parallel: int, max_cost: float) -> None:
    """What is wrong in itself is an error at once, before anything is played."""
    if parallel < 1:
        raise ScheduleError("`parallel` must be at least 1.")
    if not max_cost >= 0:
        raise ScheduleError("`max_cost` must not be less than 0.")
    for number, one in enumerate(playtests, 1):
        if not isinstance(one, Playtest):
            raise ScheduleError(f"Number {number} is no Playtest.", "Write Playtest(<your game>).")
        if one.mode not in MODES:
            raise ScheduleError(
                f"Number {number}: there is no mode {one.mode!r}.", f"Use one of: {', '.join(MODES)}."
            )
        if one.runs < 1:
            raise ScheduleError(f"Number {number}: `runs` must be at least 1.")
        read_gates(one.gates)


def _check_names(jobs: Sequence[_Job]) -> None:
    """Results are kept by name, so two playtests with one name would become one."""
    owners: dict[str, Playtest] = {}
    for job in jobs:
        if owners.setdefault(label(job.name), job.playtest) is not job.playtest:
            raise ScheduleError(
                f"Two playtests are called {job.name!r}, and results are kept by name.",
                "Give each a `name` of its own.",
            )


class _Pot:
    """The money of a schedule. Who plays takes the most that it may spend, and puts the rest back."""

    def __init__(self, money: float) -> None:
        self._left = money
        self._taken = 0
        self._change = threading.Condition()

    def take(self, wanted: float) -> float:
        """Waits while others may still put something back. 0 if the pot stays empty."""
        with self._change:
            while self._left < min(wanted, LEAST_MONEY) and self._taken:
                self._change.wait()
            got = min(wanted, self._left)
            if got < min(wanted, LEAST_MONEY) or got <= 0:
                return 0.0
            self._left -= got
            self._taken += 1
            return got

    def put_back(self, taken: float, spent: float | None) -> None:
        with self._change:
            self._left += 0.0 if spent is None else max(0.0, taken - spent)
            self._taken -= 1
            self._change.notify_all()


@dataclass
class _Stage:
    """What the playtests of a schedule share."""

    pot: _Pot
    say: Callable[[str], None]
    history: Path | None = None
    stopped: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _locks: dict[object, threading.Lock] = field(default_factory=dict)
    _prepared: dict[object, str] = field(default_factory=dict)
    _games: list[Game] = field(default_factory=list)

    def lock_for(self, key: object) -> threading.Lock:
        with self._lock:
            return self._locks.setdefault(key, threading.Lock())

    def watch(self, games: Sequence[Game]) -> None:
        """Remembers them, so that `stop` can close them. After that, nothing is started again."""
        with self._lock:
            self._games += games
        if self.stopped.is_set():
            for game in games:
                game.close()
            self.check()

    def check(self) -> None:
        if self.stopped.is_set():
            raise PlaytesterError(NOT_BEGUN)

    def stop(self) -> None:
        """Ends every playtest as Ctrl+C does, and closes every game."""
        self.stopped.set()
        with self._lock:
            games = list(self._games)
        for game in games:
            game.close()

    def prepare(self, settings: Settings) -> Settings:
        """Builds a game once, however often it is played."""
        from playtester.agents.run import check_ready
        from playtester.games import prepare

        check_ready(settings)
        if not settings.game.prepare:
            return settings
        key = (settings.folder, settings.game.prepare)
        with self.lock_for(key):
            if key not in self._prepared:
                try:
                    prepare(settings, self.say)
                except PlaytesterError as error:
                    self._prepared[key] = _say(error)
                else:
                    self._prepared[key] = ""
        if self._prepared[key]:
            raise PlaytesterError(self._prepared[key])
        return dataclasses.replace(settings, game=dataclasses.replace(settings.game, prepare=()))


@contextmanager
def _alone(stage: _Stage, source: Any) -> Iterator[None]:
    """An object is one game, so one playtest at a time has it. A class makes a new one for each."""
    makes_games = isinstance(source, Settings | type) or (callable(source) and not hasattr(source, "act"))
    if makes_games:
        yield
        return
    with stage.lock_for(id(source)):
        yield


def _play(job: _Job, stage: _Stage, plan: Plan) -> Report:
    source = stage.prepare(job.settings) if job.settings is not None else job.source

    def say(line: str) -> None:
        stage.say(f"{job.name}: {line}")

    with _alone(stage, source):
        stage.check()
        from playtester.agents.run import play_source

        return play_source(plan, source, say=say, watch=stage.watch, stopping=stage.stopped)


def _run(job: _Job, stage: _Stage) -> Result:
    if job.kept is not None:
        return job.result(kept=job.kept)
    if job.error or job.plan is None:
        return job.result(error=job.error)
    began = time.monotonic()
    taken = 0.0
    spent: float | None = 0.0
    try:
        stage.check()
        plan = job.plan
        if job.paid:
            taken = stage.pot.take(plan.max_cost)
            if not taken:
                return job.result(error="The money of this schedule (max_cost) is used up.")
            plan = dataclasses.replace(plan, max_cost=taken)
            spent = None  # Until the report says it, all of it counts as spent.
            stage.check()  # It may have waited long for the money.
        report = _play(job, stage, plan)
        spent = report.data.get("cost")
        return job.result(report=report, seconds=round(time.monotonic() - began, 1))
    except PlaytesterError as error:
        spent = 0.0  # `play` raises it only if there was no playtest at all.
        why = NOT_BEGUN if stage.stopped.is_set() else _say(error)
        return job.result(error=why, seconds=round(time.monotonic() - began, 1))
    except Exception as error:  # noqa: BLE001 - one failure must not stop the others
        return job.result(error=_say(error), seconds=round(time.monotonic() - began, 1))
    finally:
        if taken:
            stage.pot.put_back(taken, spent)


def _keep(job: _Job, result: Result, history: Path) -> None:
    """A playtest that never was has no result."""
    if result.report is None:
        return
    settings = job.settings
    box = settings.container if settings is not None else None
    boxed = box is not None and box.use != "none"
    keep(
        result.report,
        history,
        name=job.name,
        agents=job.agents,
        root=settings.root if settings is not None else Path(),
        labels=job.playtest.labels,
        version=job.version,
        container=(box.dockerfile or box.image or "the one that fits") if box and boxed else "",
        seconds=result.seconds,
    )


class Schedule:
    """Playtests that are being played: what `schedule(..., wait=False)` returns.

    running = schedule([...], wait=False)
    running.done                    # the results that are there already
    results = running.results()     # waits for all of them
    running.stop()                  # ends them now. What was under way has a report, the rest was not begun

    A script that ends before `results()` has returned ends the playtests too.
    """

    def __init__(
        self,
        jobs: Sequence[_Job],
        stage: _Stage,
        parallel: int,
        on_done: Callable[[Result], object] | None,
    ) -> None:
        self._stage = stage
        self._on_done = on_done
        self._telling = threading.Lock()
        self._futures: list[Future[Result]] = [Future() for _ in jobs]
        waiting: queue.SimpleQueue[tuple[_Job, Future[Result]]] = queue.SimpleQueue()
        for pair in zip(jobs, self._futures, strict=True):
            waiting.put(pair)
        # Not a ThreadPoolExecutor: Python waits for its threads at the end, and a model may take long.
        for _ in range(min(parallel, len(jobs))):
            threading.Thread(target=self._take_turns, args=(waiting,), daemon=True, name="playtest").start()

    def _take_turns(self, waiting: queue.SimpleQueue[tuple[_Job, Future[Result]]]) -> None:
        while True:
            try:
                job, future = waiting.get_nowait()
            except queue.Empty:
                return
            try:
                future.set_result(self._work(job))
            except BaseException as error:  # noqa: BLE001 - from `on_done`: `results` raises it
                future.set_exception(error)

    def _work(self, job: _Job) -> Result:
        result = _run(job, self._stage)
        if self._stage.history is not None:
            _keep(job, result, self._stage.history)
        if self._on_done is not None:
            with self._telling:
                self._on_done(result)
        return result

    @property
    def done(self) -> list[Result]:
        """In the order given, without those that are still to come."""
        return [one.result() for one in self._futures if one.done() and one.exception() is None]

    @property
    def finished(self) -> bool:
        return all(one.done() for one in self._futures)

    def results(self) -> list[Result]:
        """Waits until all are done. Ctrl+C closes all games before it goes on as usual."""
        try:
            with closes_games_on_sigterm():
                while wait(self._futures, timeout=0.2).not_done:
                    pass
        except BaseException:
            self.stop()
            wait(self._futures, timeout=STOP_SEC)
            raise
        return [one.result() for one in self._futures]

    def stop(self) -> None:
        self._stage.stop()


@overload
def schedule(
    playtests: Iterable[Playtest],
    *,
    parallel: int = 4,
    max_cost: float = 1.0,
    on_done: Callable[[Result], object] | None = None,
    say: Callable[[str], None] | None = None,
    folder: str | Path = ".",
    history: str | Path | None = None,
    only_changed: bool = False,
    wait: Literal[True] = True,
) -> list[Result]: ...


@overload
def schedule(
    playtests: Iterable[Playtest],
    *,
    parallel: int = 4,
    max_cost: float = 1.0,
    on_done: Callable[[Result], object] | None = None,
    say: Callable[[str], None] | None = None,
    folder: str | Path = ".",
    history: str | Path | None = None,
    only_changed: bool = False,
    wait: Literal[False],
) -> Schedule: ...


def schedule(
    playtests: Iterable[Playtest],
    *,
    parallel: int = 4,
    max_cost: float = 1.0,
    on_done: Callable[[Result], object] | None = None,
    say: Callable[[str], None] | None = None,
    folder: str | Path = ".",
    history: str | Path | None = None,
    only_changed: bool = False,
    wait: bool = True,
) -> list[Result] | Schedule:
    """Plays all of them, at most `parallel` at the same time, and returns when the last one is done.

    The results come in the order given: one for each run, and in mode single one for each agent of a run.
    `max_cost` is the most that all of them together may spend, in dollars. `on_done` gets each result as
    soon as it is there, one at a time. `say` gets a line for every step. Paths start at `folder`, and so do
    the reports of games without a folder. In the folder `history`, a small file stays of each result: see
    playtester/history.py. With `only_changed`, a run that has a whole result there, of this version of the
    game and by the same agents, is not played again. With `wait=False` it returns a `Schedule` at once.
    """
    playtests = list(playtests)
    _check(playtests, parallel, max_cost)
    kept = Path(folder) / history if history is not None else None
    if only_changed and kept is None:
        raise ScheduleError("Only a schedule with a `history` knows what has changed.", "Name its folder.")
    jobs = _all_jobs(playtests, Path(folder), kept, only_changed=only_changed)
    if kept is not None:
        _check_names(jobs)
    running = Schedule(jobs, _Stage(_Pot(max_cost), say or (lambda line: None), kept), parallel, on_done)
    return running.results() if wait else running


# plan.toml

TOP = ("parallel", "max_cost", "history", "gates")


def _nearest(word: str, words: Iterable[str]) -> str:
    known = list(words)
    near = difflib.get_close_matches(word, known, n=1)
    return f"Did you mean `{near[0]}`?" if near else f"There is: {', '.join(known)}."


def _fits(value: Any, default: Any, name: str) -> bool:
    if name in ("agents", "players", "feelings", "watch"):
        return isinstance(value, str) or (isinstance(value, list) and all(isinstance(v, str) for v in value))
    if name == "gates":
        return isinstance(value, dict)
    if name == "labels":
        return isinstance(value, dict) and all(isinstance(one, str) for one in value.values())
    if name in ("max_minutes", "max_cost"):
        return isinstance(value, int | float) and not isinstance(value, bool)
    if name in ("runs", "max_actions", "seed", "feelings_every", "reflect_every", "parallel"):
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, bool if isinstance(default, bool) or name in RULES else str)


def read_plan(file: Path) -> tuple[list[Playtest], dict[str, Any]]:
    """The playtests of a plan.toml, and what it says about all of them."""
    try:
        values: Mapping[str, Any] = tomllib.loads(file.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise ScheduleError(f"{file} cannot be read: {error.strerror}.") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise ScheduleError(f"{file} is not valid TOML: {error}.") from error
    known = {one.name: one.default for one in dataclasses.fields(Playtest)}
    for key, value in values.items():
        if key != "playtest" and key not in TOP:
            raise ScheduleError(f"{file.name} has no setting `{key}`.", _nearest(key, [*TOP, "playtest"]))
        if key in TOP and not _fits(value, None, key):
            kind = {"history": "the name of a folder", "gates": "a table"}.get(key, "a number")
            raise ScheduleError(f"{file.name}: `{key}` must be {kind}.")
    shared = values.get("gates", {})
    tables = values.get("playtest")
    if not isinstance(tables, list) or not tables:
        raise ScheduleError(f"{file.name} has no [[playtest]].", 'Add [[playtest]] and game = "<folder>".')
    for number, table in enumerate(tables, 1):
        where = f"{file.name}, [[playtest]] number {number}"
        for key, value in table.items():
            if key not in known:
                raise ScheduleError(f"{where} has no setting `{key}`.", _nearest(key, known))
            if not _fits(value, known[key], key):
                raise ScheduleError(f"{where}: `{key}` cannot be {value!r}.")
        if "game" not in table:
            raise ScheduleError(f"{where} names no game.", 'Add game = "<folder with playtester.toml>".')
        try:
            table["gates"] = dataclasses.asdict(read_gates(shared, table.get("gates", {})))
        except GatesError as error:
            raise ScheduleError(f"{where}: {error.message}", error.fix) from error
        # A plan is no part of the game. What a player notices of it is compared by itself.
        watch = _tuple(table.get("watch", ()))
        table["watch"] = (*watch, f"!{file.name}")
    return [Playtest(**table) for table in tables], {key: values[key] for key in TOP if key in values}


def most_cost(
    playtests: Sequence[Playtest], max_cost: float, folder: Path, history: Path | None = None
) -> float:
    """The most dollars that a schedule can spend. With a history, only for what has changed since."""
    jobs = _all_jobs(playtests, folder, history, only_changed=history is not None)
    to_play = [job.plan for job in jobs if job.paid and job.plan is not None and job.kept is None]
    return min(max_cost, sum(plan.max_cost for plan in to_play))
