"""The training of the whole plan. The tiny form of it is the real thing with small numbers."""

import json
import random
import re
import sys
from dataclasses import replace
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "environment")]

import moments  # noqa: E402
import train_live  # noqa: E402
import train_whole  # noqa: E402
from deeproot.blocks import MILESTONES, RECIPES  # noqa: E402
from train import FIGHT  # noqa: E402
from wishes import LIMITS, WISHES, Wisher, in_order  # noqa: E402

SMALL = replace(train_whole.QUICK, crowd=4, again=2, checks=1, tests=1)


def lines(folder):
    rows = [json.loads(line) for line in (folder / "rounds.jsonl").read_text().splitlines()]
    return [{key: value for key, value in row.items() if key != "seconds"} for row in rows]


def train(folder, rounds):
    return train_live.train(folder, rounds, SMALL, train_whole.WholeTrainer)


@pytest.fixture(scope="module")
def whole(tmp_path_factory):
    folder = tmp_path_factory.mktemp("whole")
    assert train(folder, 2)
    return folder


def test_the_lines_say_what_training_md_promises(whole):
    start, *middle, test = lines(whole)
    rounds = [row for row in middle if row["kind"] == "round"]
    assert (start["schema"], test["kind"]) == ("deeproot-training/1", "test")
    assert [row["stage"] for row in rounds] == ["untrained", "whole game", "whole game"]
    assert [row["film"]["of"] for row in rounds] == ["best plan"] * 3
    assert all(row["plan"] == in_order(row["numbers"]) for row in rounds)
    first = [row for row in middle if row["kind"] == "member" and row["round"] == 1]
    assert [row["member"] for row in first[: SMALL.crowd]] == [*range(SMALL.crowd)]
    again = first[SMALL.crowd :]  # the best have a second line, with the worlds that count
    assert [row["games"] for row in again] == [SMALL.worlds] * SMALL.again
    assert set(rounds[1]["kept"]) <= {row["member"] for row in again}
    assert all(len(row["reached"]) == 9 for row in first)
    told = (HERE / "TRAINING.md").read_text()
    for row in (start, *middle, test):
        assert not [field for field in row if field != "kind" and f"`{field}`" not in told]


def test_a_stopped_training_ends_where_an_unbroken_one_does(whole, tmp_path):
    assert train(tmp_path, 1)
    assert train(tmp_path, 2)
    assert [r for r in lines(tmp_path) if r["kind"] != "test"] == [
        r for r in lines(whole) if r["kind"] != "test"
    ]


def test_a_life_on_the_map_is_the_one_that_was_lived(whole):
    members = [row for row in lines(whole) if row["kind"] == "member"]
    told = [row for row in members if "life" in row]
    assert len(told) == SMALL.crowd + SMALL.crowd - SMALL.keep, "each new plan, once"
    for row in told:
        life = row["life"]
        assert len(life["path"]) == life["steps"] // life["every"] + 1 <= moments.PLACES
        assert [int(i in life["had"]) for i in range(9)].count(1) == sum(row["reached"])
        assert life["by"] is None or isinstance(life["by"], str)


def test_every_first_time_has_a_film_of_that_life(whole):
    told = [row for row in lines(whole) if row["kind"] == "first"]
    lived = [row["life"] for row in lines(whole) if "life" in row]
    assert len({row["name"] for row in told}) == len(told)
    assert {MILESTONES[i] for life in lived for i in life["had"]} <= {row["name"] for row in told}
    for row in told:
        film = json.loads((whole / row["film"]["file"]).read_text())
        assert film["seed"] == row["seed"]
        events = film["frames"][row["step"]].get("events", [])
        assert {"kind": "milestone", "name": row["name"]}.items() <= next(
            event for event in events if event.get("name") == row["name"]
        ).items()
        assert len(film["frames"]) - 1 <= row["step"] + moments.AFTER


def test_a_long_way_is_told_in_few_places():
    game = train_whole.Game(5)
    way = moments.Way(game)
    for _ in range(3000):
        game.step_count += 1
        way.step()
    assert way.every == 100 and len(way.path) == 31


def test_one_kind_of_training_does_not_go_on_in_the_folder_of_another(whole):
    with pytest.raises(SystemExit, match="another kind of training"):
        train_live.train(whole, 3, train_live.QUICK)


def test_it_starts_from_dice():
    plans = [train_whole.dice(random.Random(seed)) for seed in range(40)]
    assert len({tuple(in_order(plan)) for plan in plans}) == 40
    assert all(plan[name] == 0 for plan in plans for name in FIGHT)
    lives = [train_whole.life((plan, 1000 + i, 1200, 500)) for i, plan in enumerate(plans)]
    assert max(life["reached"] for life in lives) <= 3
    assert sum(life["reached"] == 0 for life in lives) >= 10


def test_children_stay_within_the_limits():
    rng = random.Random(1)
    plans = [train_whole.dice(rng) for _ in range(4)]
    lessons = [("ingot", {"coal": 1, "furnace": 1}), ("iron_pick", {"ingot": 4}), ("to live", {"food": 1})]
    for _ in range(300):
        new = train_whole.heed(rng, train_whole.child(rng, plans), *rng.choice(lessons))
        assert set(new) == set(plans[0])
        assert len(in_order(new)) == len(set(in_order(new))) <= len(WISHES)
        assert all(low <= new[name] <= high for name, (low, high) in LIMITS.items())


def test_the_bot_learns_what_is_missing_from_the_game_alone():
    """It wishes for a pick and has nothing. No recipe stands in its own files."""
    plan = train_whole.with_wishes(dict.fromkeys(LIMITS, 1.0) | dict.fromkeys(FIGHT, 0.0), ["workbench"])
    game, bot = train_live.Game(3), Wisher(plan)
    for _ in range(12):
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    assert bot.refusals == {"workbench": {"plank": 6}}
    new = train_whole.heed(random.Random(0), plan, "workbench", bot.refusals["workbench"])
    assert in_order(new) == ["plank", "workbench"]
    # Told once more, it wishes for more planks.
    more = train_whole.heed(random.Random(0), new, "workbench", bot.refusals["workbench"])
    assert in_order(more) == in_order(new)
    assert more["much.plank"] >= 6 > new["much.plank"]
    source = (HERE / "wishes.py").read_text() + (HERE / "train_whole.py").read_text()
    assert "deeproot.blocks import MILESTONES" in source
    assert not re.search(r"RECIPES|import blocks", source)
    assert len(RECIPES) == 16


def test_one_life_teaches_a_senseless_plan_something():
    """It wishes for a stone pick and nothing else. The game says what that needs, and what planks need."""
    plan = train_whole.with_wishes(dict.fromkeys(LIMITS, 8.0) | dict.fromkeys(FIGHT, 0.0), ["stone_pick"])
    assert train_whole.life((plan, 1003, 3000, 1500))["reached"] == 0
    taught = plan
    for seed in range(1003, 1006):
        _, taught = train_whole.lesson((taught, seed, 3000, 1500, seed))
    order = in_order(taught)
    assert {"log", "plank", "stone", "stone_pick"} <= set(order)
    assert order.index("log") < order.index("plank") < order.index("stone_pick")


def test_a_wish_in_vain_is_set_aside():
    """Without a pick that cuts it, there is no way to the ore. It must not try for ever."""
    amounts = dict.fromkeys(LIMITS, 1.0) | dict.fromkeys(FIGHT, 0.0)
    game, bot, doing = (
        train_live.Game(3),
        Wisher(train_whole.with_wishes(amounts, ["iron_ore", "log"])),
        set(),
    )
    while game.status == "playing" and game.step_count < 700:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        doing.add(bot.doing)
    assert {"iron_ore", "log"} <= doing


def test_a_wish_given_up_opens_only_the_stocks_that_were_missing():
    """What the game did not name stays as it is. Otherwise wishes in vain come back every few steps."""
    bot = Wisher(train_whole.with_wishes(dict.fromkeys(LIMITS, 1.0) | dict.fromkeys(FIGHT, 0.0), ["furnace"]))
    game = train_live.Game(3)
    bot.act(game.observe())
    bot.full = dict.fromkeys(bot.full, True)
    bot.refusals = {"furnace": {"stone": 8, "workbench": 1}}
    bot.give_up("furnace")
    assert [stock for stock, full in bot.full.items() if not full] == ["stone"]
    bot.give_up("rest")
    assert [stock for stock, full in bot.full.items() if not full] == ["stone"]


MEASURED = json.loads((HERE / "training" / "whole_game.json").read_text())
RUNS = {run["seed"]: run for run in MEASURED["runs"]}


def test_the_table_is_what_was_measured():
    told = (HERE / "TRAINING.md").read_text()
    earlier = MEASURED["earlier_trainer"]["wins"]
    for seed, run in RUNS.items():
        assert (run["test"]["round"], run["test"]["games"]) == (train_whole.ROUNDS, 200)
        assert f"| {seed} | {run['test']['wins']} | {earlier[str(seed)]} |" in told


def test_the_bot_of_a_round_can_be_the_first_as_well(tmp_path):
    """In a check world or in its film. The film of the first time shows the same life."""
    training = train_live.Training(tmp_path, SMALL, "whole")
    training.round, training.numbers = 7, RUNS[0]["test"]["numbers"]
    with train_live.helpers() as pool:
        trainer = train_whole.WholeTrainer(training, pool, 9)
        seen = trainer.look()
        told = list(training.lines)
        trainer.look()
        assert training.lines == told, "a first time comes once"
    names = [row["name"] for row in told]
    assert names[: seen["check"]["reached"].count(1)] == list(MILESTONES[: seen["check"]["reached"].count(1)])
    assert len(names) == len(set(names)) == max(seen["film"]["milestones"], sum(seen["check"]["reached"]))
    for row in told:
        assert (row["kind"], row["round"], row["member"]) == ("first", 7, None)
        film = json.loads((tmp_path / row["film"]["file"]).read_text())
        assert row["seed"] == film["seed"] in (seen["check"]["seeds"][0], train_live.FILM_SEED)
        assert any(event.get("name") == row["name"] for event in film["frames"][row["step"]]["events"])


def test_a_learned_plan_wins_from_the_first_step():
    """The bot of seed 0 after 30 rounds, in a world that is neither for training nor for the test."""
    numbers = RUNS[0]["test"]["numbers"]
    assert train_live.played((numbers, 2)) == (True, 9)
    assert train_whole.life((train_whole.dice(random.Random(2)), 2, 12000, 1500))["reached"] <= 2
