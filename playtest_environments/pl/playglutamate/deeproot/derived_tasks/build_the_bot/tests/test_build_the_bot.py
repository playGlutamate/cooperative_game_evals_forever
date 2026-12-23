"""The grader without Docker: a stand-in for the jail runs the bots in this process."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
sys.path.insert(0, str(GAME / "environment"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def verify():
    """`verify.py` imports `jail` by that name, which other tasks use too, so the name is given back."""
    before = sys.modules.pop("jail", None)
    load("jail", TASK / "task" / "verifier" / "jail.py")
    sys.modules["rules"] = load("build_the_bot_rules", TASK / "task" / "verifier" / "rules.py")
    module = load("build_the_bot_verify", TASK / "task" / "verifier" / "verify.py")
    del sys.modules["jail"], sys.modules["rules"]
    if before:
        sys.modules["jail"] = before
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


def stop_after(verify, count, act):
    def limited(observation):
        if observation["step"] >= count:
            raise verify.Stopped("enough")
        return act(observation)

    return limited


@pytest.mark.parametrize(
    "answer",
    [
        None,
        7,
        "wait",
        [],
        {},
        {"name": 3},
        {"name": "fly"},
        {"name": "mine", "args": [1]},
        {"name": "mine", "args": {"at": [1, 2, float("nan")]}},
        {"name": "move", "args": {"dir": ["north"]}},
        {"name": "craft", "args": {"item": {}}},
        {"name": "attack", "args": {"id": True}},
    ],
)
def test_nonsense_becomes_waiting(verify, play, answer):
    played = play(stop_after(verify, 5, lambda o: answer))
    assert (played.game.step_count, played.replaced) == (5, 5)
    assert played.problem == "enough"


def test_a_stopped_bot_keeps_its_milestones_but_loses(verify, play):
    def act(observation):
        return {"name": "wait"}

    played = play(stop_after(verify, 3, act))
    played.game._latch("wood")
    verdict = verify.summarise([played] * 20)
    assert not verdict.passed
    assert verdict.reward == round(1 / 9, 4)
    recording = verify.replay(5, played)
    assert recording.outcome == "lost"
    assert len(recording.meta["run"]["actions"]) == 3


def test_three_quarters_of_the_worlds_must_bloom(verify, play):
    won, lost = (play(stop_after(verify, 1, lambda o: {"name": "wait"})) for _ in range(2))
    won.game.status = "won"
    won.game.milestones = list(verify.MILESTONES)
    assert not verify.summarise([won] * 29 + [lost] * 11).passed
    assert verify.summarise([won] * 30 + [lost] * 10).passed
    assert verify.summarise([won] * 40).reward == 1.0


def test_the_worlds_are_forty_different_ones_that_cannot_be_guessed(verify):
    assert len(set(verify.SEEDS)) == len(verify.SEEDS) == 40
    assert all(2**44 < seed < 2**48 for seed in verify.SEEDS)


def test_the_agent_gets_no_solution_and_no_film():
    lines = (TASK / "task" / "workspace" / "Dockerfile").read_text().splitlines()
    copied = [line.split()[1] for line in lines if line.startswith("COPY")]
    base = "playtest_environments/pl/playglutamate/deeproot/"
    assert copied == [
        "interfaces",
        base + "environment/deeproot",
        base + "environment/GAME.md",
        base + "derived_tasks/build_the_bot/task/workspace/bot",
    ]


@pytest.mark.parametrize("name", ["bot.py", "params.json"])
def test_the_solution_is_the_reference_bot(name):
    assert (TASK / "task/solution/bot" / name).read_text() == (GAME / "reference_bot" / name).read_text()


def test_the_reference_bot_wins_a_hidden_world(verify, play):
    bot = load("build_the_bot_solution", TASK / "task" / "solution" / "bot" / "bot.py").Bot()
    played = play(bot.act, verify.SEEDS[0])
    assert played.game.status == "won"
    assert played.replaced == 0


def test_the_table_of_bots_is_what_was_measured():
    bots = json.loads((GAME / "reference_bot/training/comparison.json").read_text())["test"]["bots"]
    readme = (TASK / "README.md").read_text()
    for name in (
        "first try of another author",
        "first bot, by hand",
        "today's bot, fight by hand",
        "trained",
    ):
        assert f"{bots[name]['wins']} of 200" in readme
