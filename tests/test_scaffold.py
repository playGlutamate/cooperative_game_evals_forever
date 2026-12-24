"""`core.cli new` must give something that passes every check as it is, whatever it is called."""

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

from core import containers, page, scaffold, tasks
from core.errors import UsageError
from core.probes import load_environment
from core.runner import check
from core.tasks import REPO
from tests.test_openai_agent import needs_docker


@pytest.fixture
def empty(tmp_path, monkeypatch):
    """A copy of the parts of the repository that a new game uses, with no games in it."""
    for folder in ("interfaces", "core", "playtester", "taxonomy"):
        shutil.copytree(REPO / folder, tmp_path / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for file in ("pyproject.toml", ".dockerignore"):
        shutil.copy(REPO / file, tmp_path)
    monkeypatch.setattr(tasks, "ENVIRONMENTS", tmp_path / "playtest_environments")
    monkeypatch.setattr(containers, "REPO", tmp_path)
    return tmp_path


@pytest.mark.parametrize("name", ["Some-One/zebra_crossing", "ab/aa", f"ab/{'z' * 40}/{'a' * 40}"])
def test_a_new_game_passes_the_linter_and_its_own_tests(empty, name):
    scaffold.create(name)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST")}
    for command in (
        ["ruff", "check", "playtest_environments"],
        ["ruff", "format", "--check", "playtest_environments"],
        ["pytest", "-p", "no:cacheprovider", "playtest_environments"],
    ):
        done = subprocess.run(
            [sys.executable, "-m", *command], cwd=empty, env=clean, capture_output=True, encoding="utf-8"
        )
        assert done.returncode == 0, done.stdout + done.stderr


def run_tests(root, folder):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST")}
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", str(folder)]
    done = subprocess.run(command, cwd=root, env=clean, capture_output=True, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


EVERY_SEED = """
from {game}.env import {name}

from interfaces import Action, Status


def test_every_seed_can_be_won():
    for seed in range(20):
        game = {name}()
        game.reset(seed)
        for x, y in game.state()["stones"]:
            while (at := game.state()["player"]) != [x, y]:
                way = "right" if at[0] < x else "left" if at[0] > x else "down" if at[1] < y else "up"
                game.step(Action(way))
        assert game.status() is Status.WON
"""


def every_seed_can_be_won(root, environment, name):
    """In a process of its own, for a game that still has the stones of the example."""
    text = EVERY_SEED.format(game=environment.parent.name, name=name)
    (environment / "tests" / "test_every_seed.py").write_text(text, encoding="utf-8")
    code, said = run_tests(root, environment / "tests" / "test_every_seed.py")
    assert code == 0 and "1 passed" in said, said


def test_every_seed_of_a_new_game_can_be_won(empty):
    folder, _ = scaffold.create("someone/stone_seeds")
    every_seed_can_be_won(empty, folder.parent.parent / "environment", "StoneSeeds")


OTHER_RULES = '''"""Light three lamps. Nothing is left of the example."""

from interfaces import Action, GameEnvironment, Status, StepResult


class LampRow(GameEnvironment):
    def __init__(self):
        self.reset()

    def reset(self, seed=0):
        self._lit = 0
        return self.state()

    def step(self, action: Action):
        if action.name not in self.action_names():
            raise ValueError(action.name)
        if action.name == "fly" and self._lit < 3:
            self._lit += 1
        return StepResult(self.state(), self.status(), True, "")

    def state(self):
        return {"lit": self._lit}

    def load_state(self, state):
        self._lit = state["lit"]

    def status(self):
        return Status.WON if self._lit == 3 else Status.PLAYING

    def action_names(self):
        return ("wait", "fly")

    def render_png(self):
        from core.brush import Board

        return Board(3, 1, "#000000").png()
'''


def test_after_new_rules_the_tests_say_which_file_to_change(empty):
    folder, _ = scaffold.create("someone/lamp_row")
    environment = folder.parent.parent / "environment"
    (environment / "lamp_row" / "env.py").write_text(OTHER_RULES, encoding="utf-8")
    code, said = run_tests(empty, environment)
    assert code == 0, said

    code, said = run_tests(empty, folder)
    assert code == 1 and "task/solution/actions.json does not win your game" in said
    sentence = (
        "progress() in task/shared/win_lamp_row_rules.py fails on the game's state(): KeyError: 'found'"
    )
    assert sentence in said and "Traceback" not in said

    rules = folder / "task" / "shared" / "win_lamp_row_rules.py"
    broken = rules.read_text("utf-8").replace('state["found"]', '"three"')
    rules.write_text(broken, encoding="utf-8")
    assert "fails on the game's state(): ValueError: could not convert" in run_tests(empty, folder)[1]
    rules.write_text(broken.replace('"three"', 'state["lit"]'), encoding="utf-8")
    solution = [{"tool": "act", "arguments": {"actions": ["fly"] * 3}}]
    (folder / scaffold.SOLUTION).write_text(json.dumps(solution), encoding="utf-8")
    code, said = run_tests(empty, folder.parent.parent)
    assert code == 0, said


@needs_docker
def test_a_new_game_passes_check_in_the_real_containers(empty):
    folder, new_game = scaffold.create("someone/stone_walk")
    solved, nothing = check(tasks.load_task(folder))
    assert new_game and solved.passed and solved.reward == 1
    assert not nothing.passed and nothing.reward == 0


def test_a_task_can_be_added_to_a_game_that_exists(empty):
    first, _ = scaffold.create("someone/stone_hop")
    environment = first.parent.parent / "environment" / "environment.toml"
    before = environment.read_bytes()
    second, new_game = scaffold.create("someone/stone_hop/harder")
    assert not new_game and environment.read_bytes() == before
    assert [t.path.name for t in tasks.all_tasks()] == ["harder", "win_stone_hop"]
    assert json.loads((second / scaffold.SOLUTION).read_text("utf-8")) == []
    left = [p for p in empty.glob("playtest_environments/**/*") if re.search("xx[a-z]+xx", p.name.lower())]
    texts = [
        p.read_text("utf-8").lower()
        for p in empty.glob("playtest_environments/**/*")
        if p.suffix not in ("", ".pyc")
    ]
    assert not left and not any(re.search("xx[a-z]+xx", text) for text in texts)


@pytest.mark.parametrize(
    "name",
    ["game", "someone/", "someone/My Game", "../x/game", "someone/../game", "someone/json", "someone/core"],
)
def test_bad_names_write_nothing(empty, name):
    with pytest.raises(UsageError):
        scaffold.create(name)
    assert not (empty / "playtest_environments").exists()


def test_a_game_with_one_task_can_stand_for_it(empty):
    folder, _ = scaffold.create("someone/stone_one")
    assert tasks.find_task("stone_one").path == folder
    scaffold.create("someone/stone_one/second")
    with pytest.raises(UsageError, match="Its tasks are: second, win_stone_one"):
        tasks.find_task("stone_one")


def test_moves_can_be_letters_or_names():
    four = ("up", "down", "left", "right")
    assert page.read_moves("URr", four) == ["up", "right", "right"]
    assert page.read_moves("up, right", four) == ["up", "right"]
    assert page.read_moves("up", four) == ["up"]
    # Not a direction, so it is left for the caller to refuse.
    assert page.read_moves("jump", four) == ["jump"]
    assert page.read_moves("U", ("jump",)) == ["U"]


def test_nothing_is_ever_overwritten(empty):
    folder, _ = scaffold.create("someone/stone_jump")
    (folder / "README.md").write_text("mine", encoding="utf-8")
    for name in ("someone/stone_jump", "other/another_game/win_stone_jump"):
        with pytest.raises(UsageError, match="already"):
            scaffold.create(name)
    assert (folder / "README.md").read_text(encoding="utf-8") == "mine"


def test_a_change_to_the_game_shows_without_a_restart(empty):
    folder, _ = scaffold.create("someone/changing_pond")
    environment = folder.parent.parent / "environment"
    code = environment / "changing_pond" / "env.py"
    server = page.PageServer(load_environment(environment), "Pond", 0)
    try:
        works, clock = code.read_text(encoding="utf-8"), code.stat().st_mtime

        def save(text):
            nonlocal clock
            clock += 5
            code.write_text(text, encoding="utf-8")
            os.utime(code, (clock, clock))
            server.refresh()
            return server.game

        first = server.game
        server.refresh()
        assert server.game is first, "nothing changed"
        second = save(works.replace("START = (3, 2)", "START = (0, 0)"))
        assert second.state()["player"] == [0, 0] and not server.notice
        assert save("def broken(") is second and "SyntaxError" in server.notice
        assert save(works.replace("Board(WIDTH", "Boat(WIDTH")) is second and "'Boat'" in server.notice
        assert save("raise SystemExit('bye')\n") is second and "bye" in server.notice
        assert save(works).state()["player"] == [3, 2] and not server.notice
        no_picture = save(works.replace("def render_png", "def draws_later"))
        assert no_picture.state()["player"] == [3, 2] and not server.notice
        with_level = works.replace("def __init__(self)", "def __init__(self, level=1)")
        last = save(with_level)
        assert save(with_level + "\n") is last and "start it again" in server.notice, (
            "its level would be lost"
        )
    finally:
        server.server_close()


def test_the_page_plays_the_game_and_refuses_strangers(empty):
    folder, _ = scaffold.create("someone/stone_page")
    game = load_environment(folder.parent.parent / "environment")
    server = page.PageServer(game, "<Stones>", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"

    def ask(path, body=None, **headers):
        data = None if body is None else json.dumps(body).encode()
        with urllib.request.urlopen(urllib.request.Request(url + path, data, headers), timeout=5) as reply:
            return reply.read()

    try:
        assert b"&lt;Stones&gt;" in ask("/") and b"<Stones>" not in ask("/")
        assert ask("/api/frame.png").startswith(b"\x89PNG")
        assert json.loads(ask("/api/step", {"name": "right"}))["state"]["moves"] == 1
        assert "did not work" in json.loads(ask("/api/step", {"name": "fly"}))["message"]
        assert "did not work" in json.loads(ask("/api/step", []))["message"]
        assert json.loads(ask("/api/reset", {}))["state"]["moves"] == 0

        def unfinished(action):
            raise IndexError("a bug that a beginner writes")

        step, game.step = game.step, unfinished
        assert "did not work: IndexError" in json.loads(ask("/api/step", {"name": "right"}))["message"]
        game.step = step
        draw, game.render_png = game.render_png, lambda: Boat  # noqa: F821 - the commonest mistake of all
        with pytest.raises(urllib.error.HTTPError, match="500") as failed:
            ask("/api/frame.png")
        assert b"name 'Boat' is not defined" in failed.value.read()
        game.render_png = draw
        assert json.loads(ask("/api/step", {"name": "right"}))["state"]["moves"] == 1
        for path, body, headers in (
            ("/", None, {"Host": "evil.test"}),
            ("/api/reset", {}, {"Origin": "http://evil.test"}),
        ):
            with pytest.raises(urllib.error.HTTPError, match="403"):
                ask(path, body, **headers)
    finally:
        server.shutdown()
        server.server_close()


def test_every_answer_waits_for_the_whole_request(empty, answers_too_early):
    folder, _ = scaffold.create("someone/patient_page")
    server = page.PageServer(load_environment(folder.parent.parent / "environment"), "Patience", 0)
    server.game.reset()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cases = [("/api/reset", None), ("/nothing", None), ("/api/reset", "evil.test")]
    try:
        assert [c for c in cases if answers_too_early(server.server_port, *c)] == []
    finally:
        server.shutdown()
        server.server_close()
