"""The grader and the agent's own trials, without Docker. Trials start the bots as the agent does."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
BUILD = GAME / "derived_tasks" / "build_the_walker" / "task"
sys.path.insert(0, str(GAME / "environment"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def verify():
    """Other tasks use some of these module names too, so they are given back."""
    paths = {
        "jail": TASK / "task/verifier/jail.py",
        "watching": TASK / "task/shared/watching.py",
        "halfway": TASK / "task/shared/halfway.py",
        "halfway_woods": TASK / "task/verifier/halfway_woods.py",
    }
    before = {name: sys.modules.pop(name, None) for name in paths}
    for name, path in paths.items():
        load(name, path)
    module = load("halfway_verify", TASK / "task/verifier/halfway_verify.py")
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return module


@pytest.fixture
def walk(verify, monkeypatch):
    def run(act, seed=1):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, seen):
                return act(json.loads(json.dumps(seen)))

        monkeypatch.setattr(verify, "Player", Player)
        return verify.walk(seed)

    return run


@pytest.fixture
def bot(monkeypatch):
    """A bot, with the table of cards that lies beside it in the workspace."""

    def get(path):
        monkeypatch.setitem(sys.modules, "cards", importlib.import_module("wickerwood.cards"))
        return load("a_halfway_bot", TASK / path).Bot().act

    return get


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


def test_the_solution_stops_at_half_the_wood(verify, walk, bot):
    walked = walk(bot("task/solution/bot/bot.py"), verify.SEEDS[0])
    assert (walked.game.floors_cleared, walked.replaced, walked.problem) == (verify.HALF, 0, "")
    recording = verify.replay(verify.SEEDS[0], walked)
    assert recording.outcome == "playing" and recording.steps[-1].state == walked.game.to_json()


def test_the_bots_stand_in_the_order_of_the_readme(walk, bot):
    paths = ("task/workspace/bot/bot.py", "baselines/first_try.py", "baselines/second_try.py")
    floors = []
    for path in (*paths, "task/solution/bot/bot.py"):
        floors.append(sum(walk(bot(path), seed).game.floors_cleared for seed in range(6000, 6040)))
    assert floors == sorted(floors) and floors[0] < 40 * 7 < 40 * 9 < floors[-1]


def test_the_mark_and_the_score(verify, walk, bot):
    there, lost = walk(bot("task/solution/bot/bot.py")), walk(lambda seen: len(seen["options"]))
    assert (there.game.floors_cleared, lost.game.floors_cleared) == (10, 0)
    assert verify.summarise([there] * 80 + [lost] * 20).passed
    almost = verify.summarise([there] * 79 + [lost] * 21)
    assert not almost.passed and almost.reward == 0.79
    assert verify.summarise([lost] * 100).reward == 0.0
    there.game.floor, there.game.phase = 8, "map"
    assert verify.summarise([there] * 100).reward == round(1 / 3, 4)


@pytest.mark.parametrize("answer", [None, 0, 99, True, 1.0, "1", [1], {}, float("nan")])
def test_nonsense_becomes_the_last_option(verify, walk, answer):
    walked = walk(lambda seen: answer)
    assert walked.replaced == len(walked.picks) > 0
    assert not verify.summarise([walked]).passed


def test_the_hidden_woods_cannot_be_guessed(verify):
    assert len(set(verify.SEEDS)) == len(verify.SEEDS) == 100
    assert all(2**40 < seed < 2**63 for seed in verify.SEEDS)


@pytest.mark.parametrize("name", ["verifier/jail.py", "verifier/play_bot.py", "shared/watching.py"])
def test_jail_and_view_are_those_of_build_the_walker(name):
    assert (TASK / "task" / name).read_text("utf-8") == (BUILD / name).read_text("utf-8")


def test_the_agent_gets_no_solution_and_no_seed(workspace, verify):
    files = [p.relative_to(workspace).as_posix() for p in workspace.rglob("*") if p.is_file()]
    assert {"bot/bot.py", "bot/cards.py", "trial/play_bot.py", "try.py"} <= set(files)
    assert not [f for f in files if re.search("solution|film|verify|woods|baseline|players", f)]
    text = "".join((workspace / f).read_text("utf-8") for f in files)
    assert not any(str(seed) in text for seed in verify.SEEDS)


def test_trials_agree_with_the_grader(workspace, walk, bot):
    counted = attempt(workspace, "--woods", "1-12")
    floors = [walk(bot("task/workspace/bot/bot.py"), seed).game.floors_cleared for seed in range(1, 13)]
    row = next(line for line in counted.splitlines() if line.startswith("cleared"))
    assert [int(n) for n in row.split()[1:11]] == [sum(f >= n for f in floors) for n in range(1, 11)]
    assert f"Half the wood in {sum(f == 10 for f in floors)} of 12" in counted


def test_a_lost_fight_is_told_turn_by_turn(workspace):
    story = attempt(workspace, "--seed", "1")
    assert "Go on to L: a hard fight, with a charm to win   [or: M: " in story
    assert "Hollow Stag has 62 bark. At the end of this turn it will hit for 10, 2 times" in story
    assert "ends the turn with 0 guard, 0 sap unused, and in hand: Bark Up, Long Day, Husk" in story
    assert "loses 15 bark and falls" in story and "Wood 1: 3 floors, lost on floor 4 to Hollow Stag" in story


def test_a_bot_that_crashes_or_imports_the_game_is_told_why(workspace):
    (workspace / "bot/bot.py").write_text("import wickerwood\n", "utf-8")
    assert "No module named 'wickerwood' 2" in attempt(workspace, "--woods", "1-2")
    (workspace / "bot/bot.py").write_text(
        "class Bot:\n    def act(self, seen):\n        return 1 / 0\n", "utf-8"
    )
    story = attempt(workspace, "--seed", "1")
    assert "line 3, in act" in story and "ZeroDivisionError" in story


def test_the_pages_name_the_real_numbers(verify):
    text = " ".join((TASK / "task/instruction.md").read_text("utf-8").split())
    assert f"100 hidden woods, up to floor {verify.HALF}" in text
    assert f"in at least {verify.NEEDED} of them" in text and f"{verify.SECONDS:.0f} seconds" in text
    assert f"at least {verify.NEEDED} of 100" in (TASK / "README.md").read_text("utf-8")
