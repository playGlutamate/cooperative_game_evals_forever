"""The grader without Docker: a stand-in for the jail runs the bots in this process."""

import gzip
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
sys.path.insert(0, str(GAME / "environment"))

from wickerwood.engine import FLOORS, Game  # noqa: E402
from wickerwood.walk import film_of  # noqa: E402

from interfaces import canonical_json  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def verify():
    """`walker_verify.py` imports `jail` by that name, as other tasks do, so the name is given back."""
    before = sys.modules.pop("jail", None)
    load("jail", TASK / "task/verifier/jail.py")
    load("watching", TASK / "task/shared/watching.py")
    load("walker_rules", TASK / "task/verifier/walker_rules.py")
    module = load("walker_verify", TASK / "task/verifier/walker_verify.py")
    del sys.modules["jail"]
    if before:
        sys.modules["jail"] = before
    return module


@pytest.fixture(scope="module")
def solution():
    return load("build_the_walker_solution", TASK / "task/solution/bot/bot.py")


@pytest.fixture
def walk(verify, monkeypatch):
    def run(act, seed=5):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, seen):
                return json.loads(json.dumps(act(json.loads(json.dumps(seen)))))

        monkeypatch.setattr(verify, "Player", Player)
        return verify.walk(seed)

    return run


NONSENSE = [None, 0, -1, 99, 1.0, True, "1", [1], {"number": 1}, 10**400]
HOSTILE = [float("nan"), float("inf"), "\ud800", [[[]]], {}, ""]


@pytest.mark.parametrize("answer", NONSENSE + HOSTILE)
def test_nonsense_becomes_the_last_option(walk, answer):
    walked = walk(lambda seen: answer)
    honest = walk(lambda seen: len(seen["options"]))
    assert walked.replaced == len(walked.picks)
    assert walked.picks == honest.picks
    assert walked.game.phase == "lost"
    assert honest.replaced == 0


def test_a_stopped_bot_keeps_its_floors_but_does_not_win(verify, walk):
    def act(seen):
        if seen["picks"] >= 3:
            raise verify.Stopped("enough")
        return 1

    walked = walk(act)
    assert (walked.problem, len(walked.picks)) == ("enough", 3)
    verdict = verify.summarise([walked] * 60)
    assert not verdict.passed
    assert "60 walks were cut short, the first because enough" in verdict.summary
    assert verify.replay(5, walked).outcome == "playing"


def test_the_pass_mark(verify):
    won, lost = Game(1), Game(2)
    won.phase, won.floor = "won", FLOORS
    mark = verify.WINS_NEEDED

    def verdict(wins):
        return verify.summarise([verify.Walked(won)] * wins + [verify.Walked(lost)] * (60 - wins))

    assert not verdict(mark - 1).passed
    assert verdict(mark).passed
    assert verdict(60).reward == 1.0
    assert verdict(0).reward == 0.0


def test_the_woods_are_sixty_different_ones_that_cannot_be_guessed(verify):
    assert len(set(verify.SEEDS)) == 60
    assert all(2**62 < seed < 2**63 for seed in verify.SEEDS)


def test_a_bot_sees_nothing_that_a_person_would_not_know(verify):
    """Swap the luck and the hidden cards in many positions. What the bot sees must not change."""
    looked = 0
    for seed in range(20):
        game, rng = Game(2**62 + seed), random.Random(seed)
        while options := game.options():
            other = game.imagine(rng.getrandbits(63))
            assert verify.observe(other) == verify.observe(game)
            assert str(game.seed) not in json.dumps(verify.observe(game))
            game.pick(rng.choice(options))
            looked += game.fight is not None
    assert looked > 300


def test_a_game_can_be_rebuilt_from_what_is_seen(verify, solution):
    """All that matters is in the observation: the same luck gives the same rest of the game."""
    for seed in range(10):
        game, rng = Game(seed), random.Random(seed)
        while options := game.options():
            back = solution.rebuild(json.loads(json.dumps(verify.observe(game))))
            assert back.options() == options
            # A bot does not see these. They change which cards a shuffle brings, not how likely each is.
            back.rolls = game.rolls
            game.bundle.sort()
            if game.fight is not None:
                game.fight.spent.sort()
            luck = rng.getrandbits(63)
            ours, theirs = back.imagine(luck), game.imagine(luck)
            option = rng.choice(options)
            ours.pick(option)
            theirs.pick(option)
            assert verify.observe(ours) == verify.observe(theirs)
            game.pick(option)


def test_the_agent_gets_the_rules_and_none_of_our_players():
    text = (TASK / "task/workspace/Dockerfile").read_text("utf-8")
    copied = [name for line in text.splitlines() if line.startswith("COPY") for name in line.split()[1:-1]]
    base = "playtest_environments/pl/playglutamate/wickerwood/"
    task = base + "derived_tasks/build_the_walker/task/"
    rules = [base + f"environment/wickerwood/{name}.py" for name in ("__init__", "cards", "engine", "text")]
    assert copied == [*rules, task + "shared/watching.py", task + "workspace/bot"]


def test_the_instruction_names_the_real_numbers(verify):
    text = " ".join((TASK / "task/instruction.md").read_text("utf-8").split())
    assert f"in at least {verify.WINS_NEEDED} of the {len(verify.SEEDS)} woods" in text
    assert f"{verify.SECONDS:.0f} seconds in total" in text


def test_the_solution_wins_a_wood_and_the_replay_repeats_it(verify, walk, solution):
    for seed in range(1, 40):
        bot = solution.Bot()
        walked = walk(bot.act, seed)
        assert walked.replaced == 0
        if walked.game.phase == "won":
            break
    else:
        pytest.fail("no wood was won")
    recording = verify.replay(seed, walked)
    assert recording.outcome == "won"
    assert recording.steps[-1].state == walked.game.to_json()
    film = json.loads(gzip.decompress(film_of(json.loads(canonical_json(recording.to_json())))))
    assert (film["result"], len(film["picks"])) == ("won", len(walked.picks))


def test_the_submission_must_hold_a_bot(verify, monkeypatch, tmp_path):
    monkeypatch.setattr(verify, "SUBMISSION", tmp_path / "bot")
    verdict, recording = verify.grade()
    assert verdict.summary == "the folder bot/ is missing"
    assert not verdict.passed
    assert recording is None
