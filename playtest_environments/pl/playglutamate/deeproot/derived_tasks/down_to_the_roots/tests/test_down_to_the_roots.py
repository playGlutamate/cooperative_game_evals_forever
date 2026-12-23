import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "task" / "verifier"))
spec = importlib.util.spec_from_file_location("roots_player", HERE / "player.py")
player = importlib.util.module_from_spec(spec)
sys.modules["roots_player"] = player
spec.loader.exec_module(player)

from deeproot.blocks import FOOD, RECIPES  # noqa: E402
from deeproot.engine import KINDS, Game  # noqa: E402
from roots_rules import FIRST_DAY, GOALS, SEED, START, STEPS, play_first_day  # noqa: E402
from roots_session import STANCES, TOOLS, RootsSession  # noqa: E402
from roots_verify import grade  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((HERE / "task/solution/actions.json").read_text())


def use(session, tool, **arguments):
    return session.call(ToolCall(tool, arguments))


def said(session, tool, **arguments):
    return use(session, tool, **arguments).content[0].text


@pytest.fixture
def graded(tmp_path):
    def run(record):
        file = tmp_path / "session.json"
        file.write_bytes(record if isinstance(record, bytes) else json.dumps(record).encode())
        return grade(file)

    return run


@pytest.fixture(scope="module")
def solved():
    session, slowest = RootsSession(), 0.0
    for entry in SOLUTION:
        start = time.perf_counter()
        assert not session.call(ToolCall.from_json(entry)).is_error
        slowest = max(slowest, time.perf_counter() - start)
    return session, slowest


def test_the_solution_wins_within_the_calls_that_the_prompt_names(solved, graded):
    session, slowest = solved
    assert len(SOLUTION) <= 100
    assert slowest < 20  # the runner waits 60 seconds for an answer
    verdict, replay = graded(session.export())
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert replay.outcome == "won"
    assert len(replay.meta["run"]["actions"]) == verdict.metrics["steps"]


def test_the_solution_is_what_the_reference_player_does():
    assert player.play(player.PLAYERS["reference"]).calls == SOLUTION


@pytest.mark.parametrize(
    ("name", "goals"),
    [
        ("does nothing", 0),
        ("never eats", 0),
        ("takes what is near", 1),
        ("goes down without armour", 1),
        ("always keeps away from the worm", 3),
    ],
)
def test_simpler_players_get_part_of_the_credit(graded, name, goals):
    hand = player.play(player.PLAYERS[name])
    verdict, _ = graded(hand.session.export())
    assert (verdict.passed, verdict.reward) == (False, goals / 5)


def test_the_first_day_is_that_of_first_night():
    game = Game(SEED)
    play_first_day(game)
    assert (game.step_count, game.milestones[-1], game.status) == (START, "first_night", "playing")
    assert not set(GOALS) & set(game.milestones)
    assert len(FIRST_DAY) + STEPS == 12_000


@pytest.mark.parametrize(
    "record",
    [
        b"", b"{", b"[" * 100_000, [], {}, {"steps": "wait"}, {"steps": [["fly", {}]]}, {"steps": [["wait"]]},
        {"steps": [["move", {"dir": 3}]]}, {"steps": [["wait", {}]] * (STEPS + 1)},
        {"steps": [["mine", {"at": 1}]]}, {"steps": [["hold", {}]]}, {"steps": [], "milestones": list(GOALS)},
        {"steps": [["wait", {}]] * 11_000},
    ],
)  # fmt: skip
def test_a_forged_record_gets_nothing(graded, record):
    verdict, _ = graded(record)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("fly", {}), ("go_to", {"x": 3, "y": 4}), ("go_to", {"x": 3, "y": 4, "z": True}),
        ("explore", {"direction": "up", "y": 5}), ("explore", {"direction": "west", "y": 41}),
        ("collect", {"what": "deeprock", "count": 1}), ("collect", {"what": "log", "count": 0}),
        ("craft", {"item": ["plank"], "times": 1}), ("craft", {"item": "plank", "times": 41}),
        ("fight", {"stance": "win"}), ("rest", {"steps": 401}), ("eat", {"item": "log", "times": 1}),
    ],
)  # fmt: skip
def test_nonsense_costs_no_time(tool, arguments):
    session = RootsSession()
    assert use(session, tool, **arguments).is_error
    assert session.export() == {"steps": []}


def test_tools_that_cannot_help_say_so():
    session = RootsSession()
    assert "better pick" in said(session, "collect", what="gall", count=1)
    assert "outside the world" in said(session, "go_to", x=0, y=20, z=5)
    assert "carry no furnace" in said(session, "set_up", what="furnace")
    assert "no enemy" in said(session, "fight", stance="close_in") or session.export()["steps"]
    assert "did not work" in said(session, "plant")
    assert "needs" in said(session, "craft", item="iron_plate", times=1)


def test_look_is_free_and_knows_only_what_was_felt():
    session = RootsSession()
    text = said(session, "look")
    assert session.export() == {"steps": []}
    assert "gall:" not in text
    assert "heartroot" not in text
    assert "seed" not in text
    assert session.walker.map.count(b"?") > 0.8 * len(session.walker.map)


def test_a_call_ends_early_when_the_player_is_hurt():
    session = RootsSession()
    session.game.players[0].health = 20
    p = session.game.players[0]
    session.game.mobs.clear()
    husk = session.game._add("husk", p.x + 1, p.y, p.z)
    husk.health = 10**6
    session.walker.look(session.game.observe())
    assert "being hurt" in said(session, "rest", steps=400)
    assert p.health >= 10


def test_nothing_can_be_played_after_the_end(solved):
    session, _ = solved
    before = len(session.export()["steps"])
    assert "The task is over" in said(session, "rest", steps=5)
    assert len(session.export()["steps"]) == before


def test_the_prompt_tells_the_truth():
    text = (HERE / "task/instruction.md").read_text()
    rows = {line.split("`")[1]: line for line in text.splitlines() if line.startswith("| `")}
    for item, line in rows.items():
        recipe = RECIPES[item]
        assert all(f"{count} {name}" in line for name, count in recipe.needs)
        assert line.rstrip("| ").endswith(recipe.station)
        assert (f"({recipe.makes} at a time)" in line) == (recipe.makes > 1)
    assert set(rows) >= {
        "ingot",
        "furnace",
        "iron_pick",
        "iron_sword",
        "iron_helm",
        "iron_plate",
        "iron_boots",
    }
    assert f"it has {KINDS['gnaw'].health} health" in text
    for food, gives in FOOD.items():
        assert f"`{food}` gives {gives} food" in text or f"`{food}` {gives}" in text
    assert all(f"`{tool.name}`" in text for tool in TOOLS)
    assert len(STANCES) == 3
