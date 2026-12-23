"""The grader without Docker: a stand-in for the jail runs both bots in this process."""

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
sys.path.insert(0, str(GAME / "environment"))
WAIT = {"name": "wait"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def verify():
    """`verify.py` imports its neighbours by names that other tasks use too, so the names are given back."""
    names = ("quiet", "jail", "rules")
    before = {name: sys.modules.pop(name, None) for name in names}
    for name in names:
        load(name, TASK / "task" / "verifier" / f"{name}.py")
    module = load("two_bots_verify", TASK / "task" / "verifier" / "verify.py")
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return module


@pytest.fixture
def play(verify, monkeypatch):
    def run(make, seed=5, limit=None):
        class Player:
            def __init__(self, seconds, seat):
                self.act = make(seat)

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, observation):
                if limit is not None and observation["step"] >= limit:
                    raise verify.Stopped("enough")
                return self.act(json.loads(json.dumps(observation)))

        monkeypatch.setattr(verify, "Player", Player)
        return verify.play(seed)

    return run


@pytest.mark.parametrize(
    "answer",
    [None, 7, {}, {"name": "fly"}, {"name": "wait", "args": {"say": "x" * 61}}, {"name": "wait", "args": 3}],
)
def test_nonsense_becomes_waiting_for_that_player_only(play, answer):
    played = play(lambda seat: lambda o: answer if seat else WAIT, limit=5)
    assert (played.game.step_count, played.replaced) == (5, 5)
    assert played.problem == "player 1: enough"


def test_neither_sees_what_the_other_does_in_the_same_step(play):
    seen = []

    def make(seat):
        def act(o):
            if seat:
                seen.append(o["partners"][0]["said"])
            return {"name": "wait", "args": {"say": str(o["step"])}}

        return act

    play(make, limit=4)
    assert seen == ["", "0", "1", "2"]


def test_each_player_gets_its_own_observation(play):
    numbers = {0: set(), 1: set()}

    def make(seat):
        return lambda o: numbers[seat].add(o["player"]) or WAIT

    play(make, limit=3)
    assert numbers == {0: {0}, 1: {1}}


def test_17_of_40_worlds_must_bloom(verify, play):
    won, lost = (play(lambda seat: lambda o: WAIT, limit=1) for _ in range(2))
    won.game.status, won.game.milestones = "won", list(verify.MILESTONES)
    assert not verify.summarise([won] * 16 + [lost] * 24).passed
    enough = verify.summarise([won] * 17 + [lost] * 23)
    assert (enough.passed, enough.reward) == (True, 0.425)


def test_the_replay_holds_the_whole_run(verify, play):
    played = play(lambda seat: lambda o: {"name": "mine" if seat else "wait"}, limit=100)
    recording = verify.replay(5, played)
    assert recording.steps[-1].state == json.loads(json.dumps(played.game.to_json()))
    assert len(recording.meta["run"]["actions"]) == 100


def test_the_worlds_are_like_those_of_no_other_task(verify):
    others = [load(f"two_bots_{t}", TASK.parent / t / "task/verifier/rules.py").SEEDS
              for t in ("build_the_bot", "fix_the_bot")]  # fmt: skip
    assert len(set(verify.SEEDS)) == 40
    assert all(2**44 < seed < 2**48 for seed in verify.SEEDS)
    assert not set(verify.SEEDS) & {seed for seeds in others for seed in seeds}


def test_the_agent_starts_from_the_bot_that_plays_alone():
    for name in ("bot.py", "params.json"):
        assert (TASK / "task/workspace/bot" / name).read_text() == (GAME / "reference_bot" / name).read_text()
    copied = re.findall(r"^COPY (\S+)", (TASK / "task/workspace/Dockerfile").read_text(), re.MULTILINE)
    base = "playtest_environments/pl/playglutamate/deeproot/"
    assert copied == [
        "interfaces",
        base + "environment/deeproot",
        base + "environment/GAME.md",
        base + "derived_tasks/two_bots_one_world/task/workspace/bot",
    ]


def test_the_solution_is_the_reference_pair():
    reference = GAME / "reference_bot"
    solution = TASK / "task/solution/bot"
    assert (solution / "pair.py").read_text() == (reference / "pair.py").read_text()
    assert (solution / "together.json").read_text() == (reference / "training/pair/agreeing.json").read_text()


PLAY = """
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2], sys.argv[3]]
from bot import Bot
from deeproot.engine import Game
wins = 0
for seed in map(int, sys.argv[4:]):
    game, bots = Game(seed, players=2), (Bot(), Bot())
    while game.status == "playing" and game.step_count < 5000:
        asked = [json.loads(json.dumps(game.observe(n))) for n in (0, 1)]
        for number, action in enumerate([bot.act(o) for bot, o in zip(bots, asked)]):
            game.step(action["name"], action.get("args"), number)
    wins += game.status == "won"
print(wins)
"""


def wins(folder, seeds):
    repository = next(p for p in TASK.parents if (p / "interfaces").is_dir())
    command = [sys.executable, "-c", PLAY, folder, GAME / "environment", repository, *map(str, seeds)]
    return int(subprocess.run(command, capture_output=True, text=True, check=True, timeout=200).stdout)


def test_the_solution_wins_worlds_and_the_starting_bot_none(tmp_path):
    seeds = range(15_000, 15_006)
    start, solved = tmp_path / "start", tmp_path / "solved"
    shutil.copytree(TASK / "task/workspace/bot", start)
    shutil.copytree(start, solved)
    (solved / "bot.py").rename(solved / "alone.py")
    for file in (TASK / "task/solution/bot").iterdir():
        shutil.copy(file, solved)
    pair = solved / "pair.py"
    pair.write_text(pair.read_text().replace("\nfrom bot import ", "\nfrom alone import "))
    assert wins(start, seeds) == 0
    assert wins(solved, seeds) >= 3


def test_the_table_of_pairs_is_what_was_measured():
    measured = json.loads((GAME / "reference_bot/training/pair/comparison.json").read_text())
    rows = [line.replace("*", "").split("|") for line in (TASK / "README.md").read_text().splitlines()]
    told = [(int(r[2]), int(r[3])) for r in rows if len(r) == 5 and r[2].strip().isdigit()]
    names = ("knowing", "guessing", "silent", "agreeing")
    assert told == [(measured["untrained"][n]["wins"], measured["pairs"][n]["wins"]) for n in names]
