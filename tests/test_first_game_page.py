"""Follows docs/first-game.md: writes its files under a new name, plays the game and grades attempts at it."""

import importlib
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys

import pytest

from core import containers, tasks
from core.probes import probe_environment
from core.replay import build_gif
from core.runner import check
from core.tasks import REPO, find_task
from interfaces import Action, Status, ToolCall

PAGE = (REPO / "docs" / "first-game.md").read_text(encoding="utf-8")
NAME = "Canada-3"  # Has a capital, a dash and the page's own `ada` inside it.
MODULES = ("ice_fox", "ice_fox_picture", "fox_session", "fox_verify")

spec = importlib.util.spec_from_file_location("follow_first_game", REPO / "docs" / "first-game" / "follow.py")
follow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(follow)


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A repository that holds only what the page wrote and the parts its containers copy."""
    follow.write(NAME, tmp_path)
    for folder in ("interfaces", "core"):
        shutil.copytree(REPO / folder, tmp_path / folder, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(tasks, "ENVIRONMENTS", tmp_path / "playtest_environments")
    monkeypatch.setattr(containers, "REPO", tmp_path)
    game = tmp_path / "playtest_environments" / "ca" / NAME / "ice_fox"
    task = game / "derived_tasks" / "find_the_den" / "task"
    for folder in (game / "environment", task / "session", task / "verifier"):
        monkeypatch.syspath_prepend(str(folder))
    yield tmp_path
    for module in MODULES:
        sys.modules.pop(module, None)


def solution():
    return json.loads((find_task("find_the_den").directory / "solution" / "actions.json").read_text("utf-8"))


def graded(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return importlib.import_module("fox_verify").grade(path)


def test_the_page_shows_every_file_once():
    assert len(re.findall(r"^`playtest_environments/", PAGE, re.MULTILINE)) == len(follow.files("ada")) == 11
    assert "eleven files" in PAGE
    for picture in re.findall(r"\]\((media/[^)]+)\)", PAGE):
        assert (REPO / "docs" / picture).is_file()


def test_the_files_carry_the_readers_name_and_nobody_elses(root):
    for path, contents in follow.files(NAME).items():
        assert path.startswith(f"playtest_environments/ca/{NAME}/ice_fox/")
        assert not re.search(r"\bada\b", contents)
    assert find_task("find_the_den").id == f"{NAME}/ice_fox/find_the_den"


def test_nothing_is_overwritten(root):
    with pytest.raises(FileExistsError):
        follow.write(NAME, root)


def test_the_files_pass_the_checks_that_a_pull_request_must_pass(root):
    shutil.copy(REPO / "pyproject.toml", root)
    for command in (["check"], ["format", "--check"]):
        done = subprocess.run(
            [sys.executable, "-m", "ruff", *command, "playtest_environments"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stdout + done.stderr


def test_the_game_keeps_its_promises(root):
    environment = find_task("find_the_den").environment_dir
    assert [c.passed for c in probe_environment(environment)] == [True, True]


def test_the_solution_wins_as_the_page_says_and_no_shorter_one_exists(root, tmp_path):
    session = importlib.import_module("fox_session").FoxSession()
    for call in solution():
        result = session.call(ToolCall.from_json(call))
    assert "You won!" in result.content[0].text
    assert "Nothing was played" in session.call(ToolCall("move", {"move": "up"})).content[0].text
    verdict, replay = graded(tmp_path, session.export())
    assert verdict.passed and f"reference solution passes {verdict.summary}\n" in PAGE
    assert build_gif(replay).startswith(b"GIF")

    game = importlib.import_module("ice_fox").IceFox()
    seen, reached, moves = set(), [game.state()], 0
    while reached:
        moves += 1
        following = []
        for state in reached:
            for name in ("up", "down", "left", "right"):
                game.load_state(state)
                result = game.step(Action(name))
                if result.status is Status.WON:
                    assert moves == len(solution())
                    return
                key = json.dumps([result.state["fox"], result.state["fireflies"]])
                if result.status is Status.PLAYING and key not in seen:
                    seen.add(key)
                    following.append(result.state)
        reached = following
    pytest.fail("the level cannot be won")


def test_the_session_and_the_grader_agree_after_any_calls(root, tmp_path):
    module = importlib.import_module("fox_session")
    rng = random.Random(7)
    for _ in range(50):
        session = module.FoxSession()
        for _ in range(80):
            move = rng.choice(["up", "down", "left", "right", "restart", "jump", None, ["up"], {}])
            shown = session.call(ToolCall("move", {"move": move}))
            assert shown.is_error == (move not in session._game.action_names())
        assert len(session.export()["moves"]) <= 60
        verdict, replay = graded(tmp_path, session.export())
        assert replay.outcome is session._game.status()
        assert verdict.passed == (replay.outcome is Status.WON)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\x00",
        b"[" * 200_000,
        [],
        {},
        {"moves": "up"},
        {"moves": ["win"]},
        {"moves": [["up"], {}, None]},
        {"moves": ["up"] * 61},
        {"passed": True, "status": "won"},
    ],
)
def test_garbage_fails_without_a_crash(root, tmp_path, data):
    verdict, replay = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0 and replay is None


def test_almost_winning_is_not_winning(root, tmp_path):
    moves = [call["arguments"]["move"] for call in solution()]
    verdict, _ = graded(tmp_path, {"moves": moves[:-1]})
    assert not verdict.passed and verdict.reward == 0.75
    assert f"empty attempt fails {graded(tmp_path, {'moves': []})[0].summary}\n" in PAGE


@pytest.mark.skipif(shutil.which("docker") is None, reason="needs Docker")
def test_check_passes_in_the_real_containers(root):
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.skip("Docker is not running")
    solved, empty = check(find_task("find_the_den"))
    assert solved.passed and not empty.passed
