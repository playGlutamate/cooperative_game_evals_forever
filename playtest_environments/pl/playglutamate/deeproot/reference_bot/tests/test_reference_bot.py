"""The bot really wins, and the shipped curve and checkpoints belong to it."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "baselines"), str(HERE.parent / "environment")]

import train  # noqa: E402
import train_pair  # noqa: E402
from bot import DEFAULTS, Bot, trained  # noqa: E402
from hand_fight import HandFight  # noqa: E402

CURVE = json.loads((HERE / "training" / "curve.json").read_text())
ROWS = CURVE["rows"]


def checkpoint(number):
    return json.loads((HERE / "training" / "checkpoints" / f"{number:03}.json").read_text())


def test_training_curve_and_test_seeds_never_overlap():
    groups = [set(train.TRAINING_SEEDS), set(train.CURVE_SEEDS), set(train.TEST_SEEDS)]
    assert len(set().union(*groups)) == sum(map(len, groups))
    assert CURVE["curve_seeds"] == [train.CURVE_SEEDS[0], train.CURVE_SEEDS[-1]]


def test_the_first_checkpoint_is_untrained():
    assert checkpoint(0) == DEFAULTS
    assert all(DEFAULTS[name] == 0 for name in train.FIGHT)


def test_the_shipped_checkpoint_won_most_on_the_curve_seeds():
    best = max(ROWS, key=lambda row: (row["wins"], row["checkpoint"]))["checkpoint"]
    assert CURVE["shipped_checkpoint"] == best
    assert trained() == checkpoint(best)
    assert set(trained()) == set(DEFAULTS)


@pytest.mark.parametrize("seed", [7, 23, 101])
def test_the_trained_bot_wins_unaided(seed):
    _, won, reached, steps = train.whole_game((trained(), seed))
    assert (won, reached) == (True, 9)
    assert steps > 1000


@pytest.mark.parametrize("number", [0, 1, 15])
def test_the_recorded_runs_are_what_the_checkpoints_play(number):
    path = HERE.parent / "environment" / "films" / f"seed4242_checkpoint{number:03}.actions.json"
    game, bot, played = train.Game(4242), Bot(checkpoint(number)), []
    while game.status == "playing":
        played.append(bot.act(game.observe()))
        game.step(played[-1]["name"], played[-1].get("args"))
    assert json.loads(json.dumps(played)) == json.loads(path.read_text())


def test_the_recorded_run_of_the_hand_written_fight_is_real():
    path = HERE.parent / "environment" / "films" / "seed4242_hand_fight.actions.json"
    game, bot, played = train.Game(4242), HandFight({}), []
    while game.status == "playing":
        played.append(bot.act(game.observe()))
        game.step(played[-1]["name"], played[-1].get("args"))
    assert json.loads(json.dumps(played)) == json.loads(path.read_text())
    assert (game.status, len(game.milestones), game.step_count) == ("lost", 7, 1486)


def test_the_comparison_used_the_declared_seeds():
    results = json.loads((HERE / "training" / "comparison.json").read_text())
    for name, seeds in (("curve", train.CURVE_SEEDS), ("test", train.TEST_SEEDS)):
        assert results[name]["seeds"] == [seeds[0], seeds[-1]]
        assert {row["games"] for row in results[name]["bots"].values()} == {len(seeds)}


def test_the_same_game_is_played_twice_alike():
    assert train.whole_game((trained(), 4)) == train.whole_game((trained(), 4))


def test_training_moves_towards_what_scores_well():
    """The search itself, on a sum that is best at 2 for one number and at -1 for the other."""
    search = train.Search(
        {"circle.head": 0.0, "circle.body": 0.0},
        {"circle.head": 1.0, "circle.body": 1.0},
        train.random.Random(1),
    )
    for _ in range(15):
        tried = search.ask(40)
        search.tell(tried, [-((t["circle.head"] - 2) ** 2) - (t["circle.body"] + 1) ** 2 for t in tried], 8)
    assert search.centre["circle.head"] == pytest.approx(2, abs=0.2)
    assert search.centre["circle.body"] == pytest.approx(-1, abs=0.2)


def test_the_bot_is_told_nothing_but_the_observation():
    source = (HERE / "bot.py").read_text()
    assert "deeproot" not in source
    assert isinstance(Bot({}).p, dict)


@pytest.mark.parametrize("strategy", ["agreeing", "knowing"])
def test_the_recorded_pairs_are_real(strategy):
    path = HERE.parent / "environment" / "films" / f"seed4242_pair_{strategy}.actions.json"
    game, bots, taken = train.Game(4242, 2), train_pair.pair(strategy), []
    while game.status == "playing":
        taken.append([bot.act(game.observe(number)) for number, bot in enumerate(bots)])
        for number, action in enumerate(taken[-1]):
            game.step(action["name"], action.get("args"), number)
    assert json.loads(json.dumps(taken)) == json.loads(path.read_text())
    assert game.status == ("won" if strategy == "agreeing" else "lost")


def test_the_seeds_of_the_pairs_never_overlap():
    groups = [train_pair.TRAINING_SEEDS, train_pair.CURVE_SEEDS, train_pair.TEST_SEEDS]
    groups += [train.TRAINING_SEEDS, train.CURVE_SEEDS, train.TEST_SEEDS]
    assert len(set().union(*groups)) == sum(map(len, groups))
    results = json.loads((HERE / "training" / "pair" / "comparison.json").read_text())
    assert results["seeds"] == [train_pair.TEST_SEEDS[0], train_pair.TEST_SEEDS[-1]]
