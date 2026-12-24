"""Many playtests at once: order, isolation, money and plans. No model is asked."""

import dataclasses
import inspect
import json
import os
import signal
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

import playtester
from playtester import Playtest, Result, cli, schedule, scheduler
from playtester.examples.lantern import Lantern
from playtester.game import Game, GameError
from playtester.scheduler import ScheduleError, read_plan
from tests.playtester.fake_model import FakeModel, call, says, turn

GAME = """\
class Moon:
    '''A quiet game.'''
    actions = [{{"name": "wait"}}]
    turns = 0
    def reset(self): self.turns = 0
    def act(self, name, arguments):
        self.turns += 1
        {more}
    def observe(self): return "{word} " + str(self.turns)
"""


def _folder(root: Path, name: str, word: str, more: str = "pass", settings: str = "") -> Path:
    """All of them call their module the same, as `playtester init` does."""
    folder = root / name
    folder.mkdir()
    (folder / "playtester_game.py").write_text(GAME.format(word=word, more=more))
    (folder / "playtester.toml").write_text(f'[game]\npython = "playtester_game:Moon"\n{settings}')
    return folder


@pytest.fixture(autouse=True)
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _texts(result: Result) -> set[str]:
    lines = [json.loads(line) for line in (result.path / "transcript.jsonl").read_text().splitlines()]
    return {line["text"].split()[0] for line in lines if line["type"] == "step" and line["text"]}


def test_folders_with_the_same_module_name_and_a_class_side_by_side(here: Path) -> None:
    _folder(here, "one", "Sun")
    _folder(here, "two", "Rain", settings='[agent]\nmodel = "random"\nmax_actions = 3\n')
    done: list[Result] = []
    results = schedule(
        [
            Playtest("one", agents="random", max_actions=4),
            Playtest("two"),
            Playtest(Lantern, agents=["random"], runs=2, max_actions=5, name="cave"),
        ],
        on_done=done.append,
    )
    assert [(r.name, r.run, r.error) for r in results] == [
        ("one", 1, ""), ("two", 1, ""), ("cave", 1, ""), ("cave", 2, ""),
    ]  # fmt: skip
    assert _texts(results[0]) == {"Sun"} and _texts(results[1]) == {"Rain"}
    assert [r.report.actions for r in results] == [4, 3, 5, 5]
    assert all((r.path / "report.html").exists() and r.ok for r in results)
    assert len({r.path for r in results}) == 4
    assert {id(r) for r in done} == {id(r) for r in results}
    # Random players have no feelings, and none are made up.
    assert all((r.feelings, r.enjoyment, r.confusion, r.cost) == ([], None, None, 0) for r in results)


def test_one_failure_never_stops_the_others(here: Path) -> None:
    _folder(here, "good", "Sun")
    _folder(here, "dies", "Rain", more="import os; os._exit(3)")
    broken = _folder(here, "broken", "Hail")
    (broken / "playtester_game.py").write_text("class Moon oh no")
    results = schedule(
        [Playtest(name, agents="random", max_actions=3) for name in ("nowhere", "broken", "dies", "good")]
    )
    nowhere, broken_one, dies, good = results
    assert nowhere.status == "failed" and "nowhere" in nowhere.error and nowhere.path is None
    assert "SyntaxError" in broken_one.error
    assert dies.crashed and not dies.ok and dies.error == ""
    assert good.ok
    assert "FAILED" in str(nowhere) and "CRASHED" in str(dies)


def test_an_error_in_the_game_is_told(here: Path) -> None:
    _folder(here, "one", "Sun", more="{}['plank']")
    (result,) = schedule([Playtest("one", agents="random", max_actions=3)])
    assert result.report is not None and not result.crashed
    assert len(result.errors) == 1
    assert "1 kind of error in the game" in str(result)


def test_each_agent_of_a_single_playtest_has_its_own_game(here: Path) -> None:
    (here / "moves.txt").write_text("listen\n")
    results = schedule([Playtest(Lantern, agents=["random", "script:moves.txt"], max_actions=2)])
    assert [r.agents for r in results] == [("random",), ("script:moves.txt",)]
    assert [r.error for r in results] == ["", ""]


class Counter:
    """Count to three."""

    def __init__(self) -> None:
        self.number = 0

    def add(self, amount: int = 1) -> str:
        self.number += amount
        return f"It is {self.number}."


def test_an_ordinary_class_needs_no_adapter(here: Path) -> None:
    (here / "count.py").write_text("class Counter:\n    n = 0\n    def add(self):\n        self.n += 1\n")
    results = schedule([Playtest(one, agents="random", max_actions=3) for one in (Counter, "count:Counter")])
    assert [(r.error, r.report.actions) for r in results] == [("", 3), ("", 3)]


def test_an_object_is_played_by_one_at_a_time_and_a_class_by_several(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now, most = 0, 0
    lock = threading.Lock()

    def play(plan: object, open_game: object, **more: object) -> types.SimpleNamespace:
        nonlocal now, most
        with lock:
            now += 1
            most = max(most, now)
        time.sleep(0.05)
        with lock:
            now -= 1
        return types.SimpleNamespace(data={"cost": 0.0}, crashed=False)

    monkeypatch.setattr("playtester.agents.run.play", play)
    schedule([Playtest(Lantern(), agents="random", runs=4)], parallel=4)
    assert most == 1
    schedule([Playtest(Lantern, agents="random", runs=8)], parallel=3)
    assert most == 3


@pytest.mark.parametrize(
    ("spends", "made"),
    [(0.1, 5), (0.5, 4), (None, 4)],
    ids=["what is not spent goes back", "all of it is spent", "unknown counts as all"],
)
def test_all_playtests_share_one_limit_on_money(
    monkeypatch: pytest.MonkeyPatch, spends: float | None, made: int
) -> None:
    given: list[float] = []

    def play(plan: object, open_game: object, **more: object) -> types.SimpleNamespace:
        given.append(plan.max_cost)
        return types.SimpleNamespace(data={"cost": spends}, crashed=False)

    monkeypatch.setattr("playtester.agents.run.play", play)
    paid = Playtest(Lantern, agents="claude-haiku-5-5", runs=5, max_cost=0.5)
    results = schedule([paid, Playtest(Lantern, agents="random")], max_cost=2.0, parallel=3)
    assert sum(not r.error for r in results[:5]) == made
    assert not results[5].error  # What costs nothing is always played.
    assert sorted(given) == [*[0.5] * made, 1.0]  # The last one is the free one, whose limit means nothing.


def test_a_build_runs_once_for_all_runs(here: Path) -> None:
    command = f"prepare = ['{sys.executable}', '-c', 'open(\"built\", \"a\").write(\"x\")']\n"
    game = _folder(here, "one", "Sun")
    program = (
        "import playtester_game as g, playtester.adapters.python.playtester_adapter as a; a.serve(g.Moon())"
    )
    (game / "main.py").write_text(program.replace("; ", "\n"))
    package = Path(playtester.__file__).parents[1].as_posix()
    settings = (
        f"[game]\ncommand = ['{sys.executable}', 'main.py']\n{command}env = {{ PYTHONPATH = '{package}' }}\n"
    )
    (game / "playtester.toml").write_text(settings)
    results = schedule([Playtest("one", agents="random", runs=3, max_actions=2)])
    assert [r.error for r in results] == ["", "", ""]
    assert (game / "built").read_text() == "x"


@pytest.mark.parametrize(
    ("agents", "expected"),
    [(["random", "script:x"], ("random", "script:x")), ("random", ("random", "random", "random"))],
    ids=["one for each seat", "one for all"],
)
def test_several_players_share_a_game(
    monkeypatch: pytest.MonkeyPatch, agents: object, expected: tuple[str, ...]
) -> None:
    seen = {}

    def open_seats(source: object, count: int | None, mode: str, *, notice: object) -> list[object]:
        seen.update(source=source, count=count, seat_mode=mode)
        return [types.SimpleNamespace(close=lambda: None) for _ in range(count or 3)]

    def play(plan: object, open_game: object, *, open_seats: object, **more: object) -> types.SimpleNamespace:
        seen.update(agents=plan.agents, mode=plan.mode, seats=len(open_seats(len(plan.agents))))
        return types.SimpleNamespace(data={"cost": 0.0}, enjoyment=0.75, crashed=False)

    fake = types.ModuleType("playtester.together")
    fake.open_seats = open_seats
    monkeypatch.setitem(sys.modules, "playtester.together", fake)
    monkeypatch.setattr("playtester.agents.run.play", play)
    (result,) = schedule([Playtest(Lantern, mode="co-op", agents=agents)])
    assert (result.error, result.enjoyment) == ("", 0.75)
    count = 2 if len(expected) == 2 else None
    assert seen == {
        "source": Lantern, "count": count, "seat_mode": "co-op",
        "agents": expected, "mode": "co-op", "seats": len(expected),
    }  # fmt: skip


class Raft:
    """Row together: you win together."""

    players = ("red", "blue")

    def __init__(self) -> None:
        self.strokes = {"red": 0, "blue": 0}

    def row(self, player: str) -> str:
        self.strokes[player] += 1
        return f"{player} rows."

    def observe(self, player: str) -> str:
        return f"You are {player}. {self.strokes}"

    @property
    def won(self) -> bool:
        return min(self.strokes.values()) >= 3


@pytest.mark.parametrize("mode", ["multi", "co-op"])
@pytest.mark.parametrize("agents", ["random", ["random", "random"]])
def test_two_players_in_one_real_game(mode: str, agents: object) -> None:
    (result,) = schedule([Playtest(Raft, mode=mode, agents=agents, max_actions=20)])
    assert (result.error, result.status, result.ok) == ("", "won", True)
    assert {one["id"] for one in result.report.data["players"]} == {"red", "blue"}


def test_a_game_for_two_is_not_played_alone() -> None:
    (result,) = schedule([Playtest(Raft, agents="random")])
    assert "red, blue" in result.error and "co-op" in result.error


def test_run_plays_a_shared_game_too(here: Path, capsys: pytest.CaptureFixture) -> None:
    code = inspect.getsource(Raft)
    (here / "raft.py").write_text(code)
    (here / "playtester.toml").write_text('[game]\npython = "raft:Raft"\n')
    few = ["--max-actions", "9"]
    assert cli.run(["run", "--agent", "random", "--mode", "co-op", *few, "--out", "a"]) == 0
    assert cli.run(["run", "--agent", "random", "--agent", "random", "--mode", "multi", *few]) == 0
    players = json.loads((here / "a/report.json").read_text())["players"]
    assert [one["id"] for one in players] == ["red", "blue"]
    capsys.readouterr()
    assert cli.run(["run", "--agent", "random", *few, "--out", "b"]) == 2
    assert "red, blue" in (said := capsys.readouterr().err) and "--mode co-op" in said
    assert not (here / "b").exists()
    assert playtester.run("random", game=Raft, mode="co-op", max_actions=9, seed=1).status == "won"


def test_a_player_who_cannot_go_on_is_not_a_success(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: object, session: object) -> None:
        session.call("listen", {})
        raise RuntimeError("the login has ended")

    monkeypatch.setattr("playtester.agents.scripted.RandomPlayer.play", fail)
    (result,) = schedule([Playtest(Lantern, agents="random")])
    assert not result.ok and "the login has ended" in str(result)


class Slow(Lantern):
    def act(self, name: str, arguments: dict) -> None:
        time.sleep(0.02)


def test_ctrl_c_closes_the_games(monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupt(*args: object, **more: object) -> None:
        monkeypatch.undo()
        time.sleep(0.5)
        raise KeyboardInterrupt

    monkeypatch.setattr("playtester.scheduler.wait", interrupt)
    began = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        schedule([Playtest(Slow, agents="random", max_actions=2000, runs=6)], parallel=2)
    assert time.monotonic() - began < 8


def test_ctrl_c_during_the_turns_of_two_models_leaves_two_reports(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two play, a third waits for its turn. Each game is a program of its own, and none may stay behind."""
    asked, answer = threading.Semaphore(0), threading.Event()

    def brain(body: dict) -> dict:
        if not turn(body):
            return says("", call("listen"))
        asked.release()
        answer.wait(30)
        return says("too late")

    def interrupt(*args: object, **more: object) -> None:
        monkeypatch.setattr("playtester.scheduler.wait", real)
        assert asked.acquire(timeout=30) and asked.acquire(timeout=30)
        interrupted.append(time.monotonic())
        raise KeyboardInterrupt

    interrupted: list[float] = []
    real = scheduler.wait
    games: list[Game] = []
    watch = scheduler._Stage.watch
    monkeypatch.setattr(scheduler._Stage, "watch", lambda stage, new: (games.extend(new), watch(stage, new)))
    monkeypatch.setattr("playtester.scheduler.wait", interrupt)
    plan = tmp_path / "plan.toml"
    game = 'game = "playtester.examples.lantern:Lantern"'
    plan.write_text(
        f'[[playtest]]\n{game}\nagents = ["openai:small"]\nruns = 3\nmax_cost = 0.3\n', encoding="utf-8"
    )
    monkeypatch.setattr("sys.argv", ["playtester", "schedule", str(plan), "--parallel", "2", "--yes"])
    with FakeModel(brain) as model:
        monkeypatch.setenv("OPENAI_BASE_URL", model.url)
        monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
        with pytest.raises(SystemExit) as ended:
            cli.main()
        took = time.monotonic() - interrupted[0]
        answer.set()
    assert ended.value.code == 130
    assert took < 5
    reports = [
        json.loads(one.read_text(encoding="utf-8")) for one in tmp_path.glob(".playtester/runs/*/report.json")
    ]
    assert len(reports) == 2
    for report in reports:
        assert not report["complete"]
        assert report["players"][0]["ended"] == "stopped by the person who started it"
        assert report["players"][0]["input_tokens"] == 100
        assert not report["findings"]  # Our closing the game is no crash.
    said = capsys.readouterr().out
    assert said.count("STOPPED") == 2 and said.count("not begun") == 1 and "FAILED" not in said
    assert len(games) == 2
    for one in games:
        with pytest.raises(GameError):
            one.act("listen")


def test_ctrl_c_ends_the_command_with_130(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    real = scheduler.wait

    def interrupt(*args: object, **more: object) -> None:
        # Only once: the command still waits for its players, or they would print into the next test.
        monkeypatch.setattr("playtester.scheduler.wait", real)
        raise KeyboardInterrupt

    plan = tmp_path / "plan.toml"
    plan.write_text(
        '[[playtest]]\ngame = "playtester.examples.lantern:Lantern"\nagents = ["random"]\n', encoding="utf-8"
    )
    monkeypatch.setattr("playtester.scheduler.wait", interrupt)
    monkeypatch.setattr("sys.argv", ["playtester", "schedule", str(plan)])
    with pytest.raises(SystemExit) as ended:
        cli.main()
    assert ended.value.code == 130


def test_a_schedule_in_the_background_can_be_stopped() -> None:
    quick, slow = Playtest(Lantern, agents="random", max_actions=2), Playtest(Slow, agents="random", runs=3)
    began = time.monotonic()
    running = schedule([quick, dataclasses.replace(slow, max_actions=2000)], parallel=2, wait=False)
    assert time.monotonic() - began < 0.5
    while not running.done:
        time.sleep(0.01)
    assert running.done[0].ok and not running.finished
    running.stop()
    results = running.results()
    assert running.finished and len(results) == 4 and results[0].ok
    assert not any(one.ok and one.report.actions >= 2000 for one in results[1:])
    assert results[-1].status == "not begun" and "FAILED" not in str(results[-1])
    assert time.monotonic() - began < 8


@pytest.mark.parametrize(
    ("bad", "words"),
    [
        (Playtest(Lantern, mode="coop"), "no mode 'coop'"),
        (Playtest(Lantern, runs=0), "runs"),
        (Lantern, "no Playtest"),
    ],
)
def test_a_wrong_schedule_plays_nothing(bad: object, words: str) -> None:
    with pytest.raises(ScheduleError, match=words):
        schedule([Playtest(Lantern, agents="random"), bad])


PLAN = """\
parallel = 2
[[playtest]]
game = "one"
agents = ["random"]
max_actions = 3
[[playtest]]
game = "playtester.examples.lantern:Lantern"
agents = "random"
runs = 2
max_actions = 3
"""


def test_a_plan_from_the_command_line(here: Path, capsys: pytest.CaptureFixture) -> None:
    (here / "plans").mkdir()
    _folder(here / "plans", "one", "Sun")
    (here / "plans/plan.toml").write_text(PLAN)
    assert cli.run(["schedule", "plans/plan.toml", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [(row["name"], row["run"], row["actions"]) for row in rows] == [
        ("one", 1, 3),
        (cave := "playtester.examples.lantern:Lantern", 1, 3),
        (cave, 2, 3),
    ]


def test_a_plan_with_a_failure_ends_with_2(here: Path, capsys: pytest.CaptureFixture) -> None:
    (here / "plan.toml").write_text(PLAN)
    assert cli.run(["schedule", "plan.toml"]) == 2
    assert "3 playtests: 2 made, 0 with a crash, 1 failed." in capsys.readouterr().out


def test_nothing_paid_starts_without_a_yes(here: Path, capsys: pytest.CaptureFixture) -> None:
    (here / "plan.toml").write_text(PLAN.replace('"random"', '"claude-haiku-5-5"'))
    assert cli.run(["schedule", "plan.toml"]) == 2
    said = capsys.readouterr()
    assert "at most $1.00" in said.out and "--yes" in said.err


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("[[playtest]]\ngame = 'a'\nagent = 'random'", "agents"),
        ("[[playtest]]\ngame = 'a'\nruns = 'two'", "'two'"),
        ("[[playtest]]\nruns = 2", "names no game"),
        ("paralel = 3", "parallel"),
        ("parallel = 3", r"\[\[playtest\]\]"),
        ("oh no", "TOML"),
    ],
)
def test_a_wrong_plan_says_what_to_change(here: Path, text: str, words: str) -> None:
    (here / "plan.toml").write_text(text)
    with pytest.raises(ScheduleError) as error:
        read_plan(here / "plan.toml")
    import re

    assert re.search(words, f"{error.value.message} {error.value.fix}")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such signal")
def test_a_time_limit_leaves_no_game_behind(here: Path) -> None:
    game = _folder(here, "slow", "Sun", more="import time; time.sleep(0.05)")
    text = (game / "playtester_game.py").read_text()
    (game / "playtester_game.py").write_text(
        f"import os\nopen('pid', 'a').write(str(os.getpid()) + ' ')\n{text}"
    )
    code = (
        "from playtester import Playtest, schedule;"
        "schedule([Playtest('slow', agents='random', max_actions=2000)])"
    )
    env = {**os.environ, "PYTHONPATH": str(Path(playtester.__file__).parents[1])}
    running = subprocess.Popen([sys.executable, "-c", code], env=env)
    pid = game / "pid"
    until = time.monotonic() + 20
    while not (pid.exists() and pid.read_text()) and time.monotonic() < until:
        time.sleep(0.05)
    time.sleep(0.5)
    running.terminate()
    assert running.wait(20) == 128 + signal.SIGTERM
    (only,) = pid.read_text().split()  # It was not started again to look at the end of it.
    with pytest.raises(ProcessLookupError):
        os.kill(int(only), 0)


def test_what_doctor_misses_stops_a_schedule_at_once(here: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from playtester.adapters import monogame
    from playtester.checks import Need

    missing = Need("the adapter", ok=False, fix="playtester init")
    monkeypatch.setattr(monogame, "needs", lambda root: [missing])
    (here / "playtester.toml").write_text('[game]\nengine = "monogame"\n')
    began = time.monotonic()
    (result,) = schedule([Playtest(".", agents="random")])
    assert "Missing: the adapter" in result.error and "playtester init" in result.error
    assert time.monotonic() - began < 5
