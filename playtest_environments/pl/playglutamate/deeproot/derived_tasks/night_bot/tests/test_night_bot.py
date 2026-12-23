"""The grader and the agent's own trials, without Docker. Trials start the bots as the agent does."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
BUILD = GAME / "derived_tasks" / "build_the_bot" / "task" / "verifier"
sys.path.insert(0, str(GAME / "environment"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def verify():
    """Other tasks use these module names too, so they are given back."""
    paths = {
        "jail": TASK / "task/verifier/jail.py",
        "answers": TASK / "task/verifier/answers.py",
        "rules": TASK / "task/verifier/rules.py",
        "goals": TASK / "task/shared/goals.py",
    }
    before = {name: sys.modules.pop(name, None) for name in paths}
    for name, path in paths.items():
        load(name, path)
    module = load("night_bot_verify", TASK / "task/verifier/verify.py")
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return module


@pytest.fixture
def play(verify, monkeypatch):
    def run(act, seed=5):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, observation):
                return act(json.loads(json.dumps(observation)))

        monkeypatch.setattr(verify, "Player", Player)
        return verify.play(seed)

    return run


def bot(path):
    return load("a_night_bot", TASK / path).Bot().act


@pytest.fixture
def workspace(tmp_path):
    """The files as the Dockerfile lays them out."""
    for line in (TASK / "task/workspace/Dockerfile").read_text("utf-8").splitlines():
        if not line.startswith("COPY"):
            continue
        *sources, target = line.split()[1:]
        for source in map(REPOSITORY.joinpath, sources):
            to = tmp_path / target / (source.name if target.endswith("/") else "")
            to.parent.mkdir(exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, to, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copyfile(source, to)
    return tmp_path


def attempt(workspace, *args):
    command = [sys.executable, "try.py", *args]
    done = subprocess.run(command, cwd=workspace, capture_output=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_the_solution_reaches_all_goals_in_a_hidden_world(verify, play):
    played = play(bot("task/solution/bot/bot.py"), verify.SEEDS[0])
    assert played.goals == list(verify.GOALS) and played.game.step_count == verify.DAWN == 760
    assert (played.replaced, played.problem, played.killer) == (0, "", "")
    recording = verify.replay(verify.SEEDS[0], played)
    assert recording.outcome == "won" and len(recording.meta["run"]["actions"]) == 760


def test_the_example_works_by_day_and_dies_at_night(verify, play):
    played = play(bot("task/workspace/bot/bot.py"))
    assert played.goals == ["wood", "workbench"]
    assert played.killer == "husk" and 360 < played.game.step_count < 760
    assert verify.replay(5, played).outcome == "lost"


def test_the_mark_and_the_score(verify, play):
    full, example = play(bot("task/solution/bot/bot.py")), play(bot("task/workspace/bot/bot.py"))
    assert verify.summarise([full] * 37 + [example] * 3).passed
    almost = verify.summarise([full] * 36 + [example] * 4)
    assert not almost.passed and almost.reward == 0.9
    nothing = verify.summarise([example] * 40)
    assert (nothing.passed, nothing.reward) == (False, 0.0)
    assert [c.passed for c in nothing.checks] == [True, True, False, False]


def test_a_goal_counts_without_those_before_it(verify, play):
    played = play(lambda seen: {"name": "wait"})
    played.game.latched = ["first_night"]
    assert played.goals == ["first_night"]


def test_nonsense_becomes_waiting(verify, play):
    def act(seen):
        if seen["step"] == 5:
            raise verify.Stopped("enough")
        return [None, 7, {"name": "fly"}, {"name": "craft", "args": {"item": {}}}, {}][seen["step"]]

    played = play(act)
    assert (played.game.step_count, played.replaced, played.problem) == (5, 5, "enough")


def test_the_hidden_worlds_are_forty_that_nobody_can_guess(verify):
    assert len(set(verify.SEEDS)) == len(verify.SEEDS) == 40
    assert all(2**44 < seed < 2**48 for seed in verify.SEEDS)


@pytest.mark.parametrize("name", ["answers.py", "jail.py", "play_bot.py"])
def test_the_jail_is_that_of_the_other_bot_tasks(name):
    assert (TASK / "task/verifier" / name).read_text("utf-8") == (BUILD / name).read_text("utf-8")


def test_the_agent_gets_no_solution_seed_or_film(workspace):
    files = [p.relative_to(workspace).as_posix() for p in workspace.rglob("*") if p.is_file()]
    assert "bot/bot.py" in files and "trial/play_bot.py" in files
    assert not [f for f in files if re.search("solution|film.*json|rules|verify|baseline", f)]
    text = "".join((workspace / f).read_text("utf-8") for f in files)
    assert not any(
        str(seed) in text.replace("_", "") for seed in load("r", TASK / "task/verifier/rules.py").SEEDS
    )


def test_trials_agree_with_the_grader(workspace, play):
    table = attempt(workspace, "--worlds", "3")
    assert "All 4 goals in 0 of 3 worlds" in table
    for seed in (1, 2, 3):
        played = play(bot("task/workspace/bot/bot.py"), seed)
        assert f"killed at step {played.game.step_count} by: husk" in table
    shutil.copyfile(TASK / "task/solution/bot/bot.py", workspace / "bot/bot.py")
    assert "All 4 goals in 2 of 2 worlds" in attempt(workspace, "--worlds", "2")


def test_one_world_is_told_and_drawn(workspace):
    story = attempt(workspace, "--seed", "3")
    assert "craft workbench" in story and "2 of 4 goals, killed at step" in story
    assert "@" in story and "carried {" in story
    picture = (workspace / "last.png").read_bytes()
    width, height = (int.from_bytes(picture[at : at + 4]) for at in (16, 20))
    size = int.from_bytes(picture[33:37])
    pixels = zlib.decompress(picture[41 : 41 + size])
    assert len(pixels) == height * (1 + 3 * width) and height > 600


def test_a_bot_that_crashes_or_imports_the_game_is_told_why(workspace):
    (workspace / "bot/bot.py").write_text("import deeproot\n", "utf-8")
    assert "No module named 'deeproot'" in attempt(workspace, "--worlds", "1")
    (workspace / "bot/bot.py").write_text(
        "class Bot:\n    def act(self, seen):\n        return 1 / 0\n", "utf-8"
    )
    story = attempt(workspace, "--seed", "1")
    assert "line 3, in act" in story and "ZeroDivisionError" in story


def test_the_readme_and_the_prompt_name_the_mark(verify):
    for page in ("README.md", "task/instruction.md"):
        assert f"{verify.WINS_NEEDED} of" in (TASK / page).read_text("utf-8")
