"""The strange rules, the grader without Docker, and what the texts say."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
FILES = {
    "answers": TASK / "task/verifier/answers.py",
    "island": TASK / "task/shared/island.py",
    "understanding": TASK / "task/shared/understanding.py",
    "quiet": TASK / "task/verifier/quiet.py",
    "jail": TASK / "task/verifier/jail.py",
    "rules": TASK / "task/verifier/rules.py",
    "verify": TASK / "task/verifier/verify.py",
    "skills": TASK / "task/solution/bot/skills.py",
    "bot": TASK / "task/solution/bot/bot.py",
}
sys.path[:0] = [str(GAME / "environment"), str(GAME / "graders")]

from deeproot import engine  # noqa: E402
from deeproot.blocks import ID, LAYER, RECIPES, ROW  # noqa: E402
from hostile import LINES  # noqa: E402


@pytest.fixture(scope="module")
def our():
    """Other tasks have modules with these names too, so the names are given back."""
    before = {name: sys.modules.pop(name, None) for name in FILES}
    found = {}
    for name, path in FILES.items():
        if name == "quiet" and sys.platform != "linux":
            continue
        spec = importlib.util.spec_from_file_location(name, path)
        found[name] = sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(found[name])
    for name, module in before.items():
        sys.modules.pop(name, None)
        if module:
            sys.modules[name] = module
    return type("Our", (), found)


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the grader and its jail run on Linux")


def on_island(our, number=3, **changed):
    """A player who stands between a workbench and a furnace and has everything."""
    rules = our.island.rules_of(number)
    game = our.island.Island(5, our.island.Rules(**(rules.to_json() | changed)))
    p = game.players[0]
    for side, block in ((1, "workbench"), (-1, "furnace")):
        game.blocks[p.x + side + ROW * p.z + LAYER * p.y] = ID[block]
    p.inventory = dict.fromkeys(("log", "plank", "stone", "dirt", "coal", "iron_ore", "ingot", "meat"), 50)
    game.mobs = []
    return game


def crafted(game, item, use):
    done = game.step("craft", {"item": item, "use": use})
    return done, game.message


def test_every_island_is_within_the_ranges(our):
    seen = {item: set() for item in RECIPES}
    for number in range(400):
        rules = our.island.rules_of(number)
        assert rules == our.island.rules_of(number)
        assert set(rules.recipes) == set(RECIPES) == set(our.island.RANGES)
        for item, need in rules.recipes.items():
            r = our.island.RANGES[item]
            (main, n), *other = need.items()
            assert main in r.main
            assert r.amount[0] <= n <= r.amount[1]
            assert len(other) <= 1
            for name, k in other:
                assert name in r.also
                assert name != main
                assert r.extra[0] <= k <= r.extra[1]
            seen[item].add(tuple(need))
        assert [rules.food[name] for name in ("berry", "meat", "glowcap")].count(0) == 1
        assert all(low <= rules.tiers[name] <= high for name, (low, high) in our.island.TIERS.items())
    assert len(seen["iron_pick"]) == 6
    assert len(seen["workbench"]) == 2


def test_the_text_states_the_ranges_as_they_are(our):
    text = (TASK / "task/instruction.md").read_text()
    told = {}
    for row in re.findall(r"^\| (`.*?) \| (\d.*?) \| (.*?) \|$", text, re.M):
        for item in re.findall(r"`(\w+)`", row[0]):
            told[item] = row[1:]
    assert set(told) == set(RECIPES)
    chances = {"in half": 0.5, "in 8 of 10": 0.8, "in 6 of 10": 0.6}
    for item, (main, second) in told.items():
        r = our.island.RANGES[item]
        numbers = [int(n) for n in re.findall(r"\b\d+\b", main)]
        assert (min(numbers), max(numbers)) == r.amount, item
        assert set(re.findall(r"`(\w+)`", main)) == set(r.main)
        chance = next((c for words, c in chances.items() if second.startswith(words)), None)
        if second == "none":
            assert not r.also
            continue
        assert r.second == (1.0 if chance is None else chance), item
        amounts = second.split("cases, ")[-1]
        assert tuple(int(n) for n in re.findall(r"\d+", amounts)) == r.extra, item
        assert set(re.findall(r"`(\w+)`", amounts)) == set(r.also), item
    assert f"at least {our.rules.WINS_NEEDED} of the {len(our.rules.ISLANDS)} islands" in text


def test_the_text_does_not_say_how_to_do_it():
    text = (TASK / "task/instruction.md").read_text().lower()
    for hint in ("one of each", "small test", "probe", "start with", "try first", "tip"):
        assert hint not in text


def test_a_right_craft_works_and_uses_everything_up(our):
    recipes = our.island.rules_of(3).recipes | {"stone_pick": {"stone": 3, "log": 2}}
    game = on_island(our, recipes=recipes)
    assert crafted(game, "stone_pick", {"stone": 5, "log": 2}) == (True, "")
    bag = game.players[0].inventory
    assert (bag["stone"], bag["log"], bag["stone_pick"]) == (45, 48, 1)
    assert "stone_tools" in game.latched


def test_a_wrong_craft_loses_everything_and_says_why(our):
    recipes = our.island.rules_of(3).recipes | {"stone_pick": {"stone": 3, "log": 2}}
    game = on_island(our, recipes=recipes)
    done, said = crafted(game, "stone_pick", {"stone": 2, "dirt": 4})
    assert (done, said) == (
        False,
        "stone_pick spoiled: dirt has no place in it, too little stone, something is missing",
    )
    bag = game.players[0].inventory
    assert (bag["stone"], bag["dirt"], bag["log"], bag.get("stone_pick")) == (48, 46, 50, None)
    assert {"kind": "spoiled", "item": "stone_pick"} in game.events
    assert "stone_tools" not in game.latched


def test_what_cannot_be_tried_loses_nothing(our):
    game = on_island(our)
    before = dict(game.players[0].inventory)
    assert crafted(game, "furnace", {"stone": 51}) == (False, "you do not have what you want to put in")
    assert crafted(game, "furnace", {"gold": 1})[0] is False
    game.blocks = bytearray(len(game.blocks))
    assert crafted(game, "furnace", {"stone": 14}) == (False, "furnace needs a workbench within 4 blocks")
    for use in (None, {}, [], {"stone": 0}, {"stone": -3}, {"stone": True}, {"stone": 1.5}, {3: 1}):
        with pytest.raises(ValueError):
            game.step("craft", {"item": "furnace", "use": use})
    assert game.players[0].inventory == before


def test_picks_food_and_dusk_are_those_of_the_island(our):
    game = on_island(our, tiers={"coal_ore": 2, "iron_ore": 1, "deeprock": 2, "gall": 3})
    p = game.players[0]
    p.inventory |= {"wood_pick": 1, "berry": 5}
    at = [p.x, p.y, p.z + 1]
    for block, said in (("coal_ore", "coal_ore: your pick is too weak"), ("iron_ore", "")):
        game.blocks[at[0] + ROW * at[2] + LAYER * at[1]] = ID[block]
        game.step("mine", {"at": at})
        assert game.message == said
    game = on_island(our, food={"cooked_meat": 7, "meat": 0, "glowcap": 2, "berry": 3}, dusk=0.62)
    p = game.players[0]
    p.food, p.inventory["berry"] = 10, 5
    game.step("eat", {"item": "berry"})
    assert (p.food, p.health, game.message) == (13, 20, "")
    game.step("eat", {"item": "meat"})
    assert (p.food, p.health, game.message) == (13, 16, "the meat made you ill")
    events = []
    while game.step_count < 300:
        game.step("wait")
        events += [(event["kind"], round(game.day, 2)) for event in game.events if event["kind"] == "dusk"]
    assert events == [("dusk", 0.62)]


def test_the_normal_game_is_as_it_was(our):
    """Also after an island has raised an error in the middle of a step."""
    names = ("BLOCKS", "FOOD", "DUSK", "_DO", "RECIPES")
    before = [getattr(engine, name) for name in names]
    game = on_island(our)
    crafted(game, "furnace", {"stone": 14, "log": 4})
    with pytest.raises(ValueError):
        game.step("craft", {"item": "furnace"})
    assert all(getattr(engine, name) is value for name, value in zip(names, before, strict=True))
    normal = engine.Game(5)
    normal.players[0].inventory = {"log": 1}
    assert normal.step("craft", {"item": "plank"})
    assert normal.players[0].inventory == {"plank": 4}


@pytest.mark.parametrize("number", range(len(LINES)))
def test_no_hostile_line_gets_past_the_rule(our, number):
    try:
        answer = json.loads(LINES[number].encode("utf-8", "surrogatepass"))
    except (ValueError, RecursionError):
        answer = None
    action = our.understanding.action_of(answer)
    assert len(json.dumps(action)) < 700


def test_what_goes_into_a_craft_is_read_and_nothing_else(our):
    def read(use, name="craft"):
        return our.understanding.action_of({"name": name, "args": {"item": "plank", "use": use}})

    assert read({"log": 2}) == {"name": "craft", "args": {"item": "plank", "use": {"log": 2}}}
    assert read({"log": 2}, "wait") == {"name": "wait", "args": {"item": "plank"}}
    many = {f"m{n}": 1 for n in range(9)}
    for use in (5, "log", [1, 2, 3], many, {"x" * 101: 1}, {"\ud800": 1}, {"log": 10**7}, {"log": True},
                {"log": 0}, {"log": float("nan")}, {"log": [1]}, {"log": {}}):  # fmt: skip
        assert read(use) is None, use


@pytest.fixture
def play(our, monkeypatch):
    def run(act, seed=5, number=5):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, observation):
                return act(json.loads(json.dumps(observation)))

        monkeypatch.setattr(our.verify, "Player", Player)
        return our.verify.play(seed, number)

    return run


def stop_after(our, count, act):
    def limited(observation):
        if observation["step"] >= count:
            raise our.verify.Stopped("enough")
        return act(observation)

    return limited


def test_the_bot_is_told_nothing_about_the_rules(our, play):
    """Not by a key of its own, and not by a word that is in the rules of this island only."""
    normal, seen = set(engine.Game(5).observe()), []
    play(stop_after(our, 3, lambda o: seen.append(o) or {"name": "wait"}))
    assert all(set(o) == normal for o in seen)
    assert not any(str(our.island.rules_of(5).dusk) in json.dumps(o) for o in seen)


def test_nonsense_becomes_waiting(our, play):
    answers = iter(
        [None, {"name": "craft"}, {"name": "craft", "args": {"item": "plank", "use": {"log": -1}}}]
    )
    played = play(stop_after(our, 3, lambda o: next(answers)))
    assert (played.game.step_count, played.replaced, played.problem) == (3, 3, "enough")


def test_only_the_last_five_milestones_count_for_the_reward(our, play):
    lost = play(stop_after(our, 1, lambda o: {"name": "wait"}))
    lost.game.milestones = list(our.verify.MILESTONES[:4])
    assert our.verify.summarise([lost] * 40).reward == 0
    won = play(stop_after(our, 1, lambda o: {"name": "wait"}))
    won.game.status, won.game.milestones = "won", list(our.verify.MILESTONES)
    needed = our.rules.WINS_NEEDED
    assert not our.verify.summarise([won] * (needed - 1) + [lost] * (41 - needed)).passed
    verdict = our.verify.summarise([won] * needed + [lost] * (40 - needed))
    assert verdict.passed
    assert verdict.reward == needed / 40


def test_the_islands_cannot_be_guessed_and_their_worlds_tell_nothing(our):
    worlds, numbers = zip(*our.rules.ISLANDS, strict=True)
    assert len({*worlds, *numbers}) == 80
    assert all(2**45 <= n < 2**48 for n in (*worlds, *numbers))


def test_the_solution_wins_an_open_island_and_the_replay_plays_it_again(our, play):
    played = play(our.bot.Bot().act, 1001, 1001)
    assert played.game.status == "won"
    assert (played.replaced, played.problem) == (0, "")
    assert played.spoiled > 3
    recording = our.verify.replay(1001, 1001, played)
    assert recording.outcome == "won"
    assert recording.meta["run"]["rules"] == 1001
    assert recording.steps[-1].state == played.game.to_json()


def test_the_given_bot_knows_the_normal_game_only():
    text = (TASK / "task/workspace/bot/bot.py").read_text()
    normal = json.loads(re.search(r"NORMAL = (\{.*?\n\})", text, re.S)[1].replace(",\n}", "\n}"))
    assert normal == {item: dict(recipe.needs) for item, recipe in RECIPES.items()}
    for folder in ("workspace", "solution"):
        for copy, name in (("skills.py", "bot.py"), ("params.json", "params.json")):
            assert (TASK / "task" / folder / "bot" / copy).read_text() == (
                GAME / "reference_bot" / name
            ).read_text()


@pytest.mark.parametrize("name", ["quiet.py"])
def test_the_filter_is_the_one_of_the_two_bots(name):
    other = GAME / "derived_tasks" / "two_bots_one_world" / "task" / "verifier"
    assert (TASK / "task/verifier" / name).read_text() == (other / name).read_text()


def test_the_agent_gets_no_solution_and_no_hidden_island():
    lines = (TASK / "task/workspace/Dockerfile").read_text().splitlines()
    copied = " ".join(line for line in lines if line.startswith("COPY"))
    for secret in ("solution", "baselines", "rules.py", "verify.py", "films", "reference_bot"):
        assert secret not in copied


def test_the_table_is_what_was_measured():
    results = json.loads((TASK / "baselines/results.json").read_text())
    readme = (TASK / "README.md").read_text()
    assert results["islands"] == [2000, 2199]
    rows = {
        (int(wins), float(reward), float(reached))
        for wins, reward, reached in re.findall(
            r"\| (\d+) of 200 \| ([\d.]+) \| ([\d.]+) \|", readme.replace("**", "")
        )
    }
    assert rows == {(r["wins"], r["reward"], round(r["milestones"], 1)) for r in results["bots"].values()}
