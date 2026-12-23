from __future__ import annotations

import importlib.util
import json
import re
import sys
import threading
import tomllib
import urllib.request
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
WORKSPACE = TASK / "task" / "workspace"


def load(name, file):
    """By path: other tasks also have a `measure.py` and a `keeper.py`."""
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def task():
    """This task's own modules, under their own names and only while these tests run."""
    names = ("islands", "keeper", "measure", "grade", "measure_island", "play_island")
    path, others = list(sys.path), {name: sys.modules.pop(name, None) for name in names}
    load("measure_island", TASK / "measure_island.py")
    yield load("play_island", TASK / "play_island.py")
    sys.path[:] = path
    for name, module in others.items():
        sys.modules.pop(name, None)
        if module:
            sys.modules[name] = module


@pytest.fixture
def quick(task, monkeypatch):
    """A keeper that hardly tries. What it finds does not matter to these tests."""
    monkeypatch.setattr(sys.modules["measure"], "SEARCHES", 1)
    monkeypatch.setattr(sys.modules["measure"], "GAMES", 1)


EXAMPLE = json.loads((WORKSPACE / "example.json").read_text(encoding="utf-8"))
RECORDS = sorted((TASK / "records").glob("*.json"))


def changed(**new):
    return {**EXAMPLE, **new}


def with_tile(row, place, tile):
    rows = [text.split() for text in EXAMPLE["map"]]
    rows[row][place] = tile
    return changed(map=[" ".join(cells) for cells in rows])


def judged(tmp_path, data):
    file = tmp_path / "island.json"
    file.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    sys.modules["grade"].main(file, tmp_path)
    return json.loads((tmp_path / "verdict.json").read_text())


def as_design(island):
    """An island of the game's own, written as somebody would hand it in."""
    from neapholm.engine import HEXES, RADIUS
    from neapholm.text import BUILT_LETTERS, LETTERS

    def cell(at):
        tile = island.tiles[at]
        return f"{tile.height}{BUILT_LETTERS.get(tile.built) or LETTERS[tile.ground]}"

    rows = [" ".join(cell(at) for at in HEXES if at[1] == r) for r in range(-RADIUS, RADIUS + 1)]
    winds = [night.gale for night in island.nights if night.gale]
    masters = [craft.value for craft in island.masters]
    return {"map": rows, "phase": 0, "winds": winds, "masters": masters, "plan": []}


def test_every_island_of_the_game_could_be_handed_in(task, tmp_path):
    from neapholm.engine import make_island

    file = tmp_path / "island.json"
    for seed in range(60):
        island, found = make_island(seed), None
        for phase in range(3):
            file.write_text(json.dumps({**as_design(island), "phase": phase}), encoding="utf-8")
            read = sys.modules["islands"].read_design(file).island
            found = read if read == island else found
        assert found == island, f"island {seed}"


def test_the_page_and_the_board_start_with_the_same_example():
    page = (TASK / "task" / "instruction.md").read_text(encoding="utf-8")
    assert json.loads(re.search(r"```json\n(.*?)```", page, re.DOTALL)[1]) == EXAMPLE
    board = tomllib.loads((TASK / "record.toml").read_text(encoding="utf-8"))
    assert json.loads(board["start"]) == EXAMPLE


def test_the_example_measures_what_the_page_says(task):
    page = (TASK / "task" / "instruction.md").read_text(encoding="utf-8")
    measure = sys.modules["measure"]
    found = measure.measure(sys.modules["islands"].read_design(WORKSPACE / "example.json"))
    assert measure.as_json(found) == json.loads(re.search(r'^\{"margin".*\}$', page, re.MULTILINE)[0])
    assert f"at least {measure.MARK} people more" in page


def test_the_grader_does_not_use_the_luck_that_the_page_gives_away(task):
    measure, grade = sys.modules["measure"], sys.modules["grade"]
    assert grade.LUCK >= 1000 > measure.SEARCHES
    assert str(grade.LUCK) not in (TASK / "task" / "instruction.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("file", RECORDS, ids=lambda f: f.stem)
def test_a_record_is_as_far_ahead_as_its_name_says(task, file):
    name = re.fullmatch(r"(\d\d)_[A-Za-z0-9-]+", file.stem)
    assert name, "name it like 31_your-github-name.json"
    measure = sys.modules["measure"]
    found = measure.measure(sys.modules["islands"].read_design(file), sys.modules["grade"].LUCK)
    assert (found.margin, found.problem) == (int(name[1]), "")


def test_the_reference_wins_and_can_be_played_back(task, quick):
    from neapholm.env import Neapholm

    design = sys.modules["islands"].read_design(TASK / "task" / "solution" / "island.json")
    replay = sys.modules["grade"].recording(design)
    assert replay.outcome == "won"
    game = Neapholm()
    game.load_state(replay.initial_state)
    for step in replay.steps:
        result = game.step(step.action)
        assert result.changed
        assert result.state == step.state


@pytest.mark.parametrize(
    ("people", "searches", "passed", "reward"),
    [
        (50, (20, 3, 10), True, 0.5),
        (48, (24, 3), True, 0.4),
        (43, (24, 3), False, 0.2),  # too close
        (60, (25, 3), False, 0.2),  # the keeper wins too
        (24, (0, 3), False, 0.2),  # nobody wins
        (3, (30,), False, 0.0),
        (65, (3,), True, 1.0),
    ],
)
def test_verdicts(task, people, searches, passed, reward):
    from neapholm.engine import make_island

    island = make_island(0)
    island.hands = people
    found = sys.modules["measure"].Measured(island, None, searches)
    verdict = sys.modules["grade"].judge(found)
    assert (verdict.passed, verdict.reward) == (passed, reward)
    assert (found.problem == "") == passed


def test_a_poor_plan_fails_but_can_be_watched(task, quick, tmp_path):
    verdict = judged(tmp_path, EXAMPLE)
    assert not verdict["passed"]
    replay = json.loads((tmp_path / "replay.json").read_text())
    assert replay["outcome"] == "lost"
    assert [step["action"]["name"] for step in replay["steps"]].count("sleep") == 24


def test_orders_that_are_not_possible_are_skipped(task, tmp_path):
    file = tmp_path / "island.json"
    file.write_text(json.dumps(changed(plan=["fell E5", "comb E5", "learn farmer", "field Z9", "comb"])))
    _, steps = sys.modules["islands"].carry_out(sys.modules["islands"].read_design(file))
    assert {step.action.name for step in steps[1:]} == {"sleep"}
    assert steps[0].action.name == "comb"


def test_a_keeper_that_breaks_down_has_not_lost(task, tmp_path, monkeypatch):
    def broken(*_):
        raise KeyError((1, 0))

    monkeypatch.setattr(sys.modules["measure"], "search", broken)
    verdict = judged(tmp_path, EXAMPLE)
    assert (verdict["passed"], verdict["reward"]) == (False, 0.0)
    assert "cannot play this island" in verdict["summary"]


@pytest.mark.parametrize(
    ("data", "why"),
    [
        ("", "not valid JSON"),
        ("[" * 9000, "not valid JSON"),
        ("[]", "must have exactly"),
        (" " * 70000, "more than 65536 bytes"),
        (changed(food=99), "must have exactly"),
        (changed(map="0~"), "map must be a list"),
        (changed(map=EXAMPLE["map"][:8]), "map must have 9 rows"),
        (changed(map=[*EXAMPLE["map"][:8], 5]), "row I of the map must have 5 tiles"),
        (with_tile(0, 0, "9g"), "A1 is '9g'"),
        (with_tile(0, 0, "1x"), "A1 is '1x'"),
        (with_tile(0, 0, "²g"), "A1 is"),
        (with_tile(0, 0, "0g"), "height 0 are shallows"),
        (with_tile(0, 0, "2~"), "height 0 are shallows"),
        (with_tile(0, 0, "2r"), "rock is only found"),
        (with_tile(0, 0, "3w"), "woods only grow below height 3"),
        (with_tile(0, 0, "4H"), "the hall (H) stands at E5"),
        (with_tile(4, 4, "4g"), "the hall (H) stands at E5"),
        (with_tile(4, 4, "5H"), "the hall stands at height 4"),
        (with_tile(0, 0, "3T"), "one lighthouse"),
        (with_tile(4, 5, "3r"), "one lighthouse"),
        (with_tile(4, 6, "4r"), "highest rock"),
        (with_tile(4, 6, "5g"), "tiles of height 5"),
        (changed(phase=3), "phase must be"),
        (changed(phase=True), "phase must be"),
        (changed(phase=[]), "phase must be"),
        (changed(winds=["east"] * 10), "winds must be 11"),
        (changed(winds=["up"] * 11), "winds must be 11"),
        (changed(winds=[["east"]] * 11), "winds must be 11"),
        (changed(winds=["east", "west"] + ["east"] * 9), "next to each other"),
        (changed(masters=["farmer"] * 4), "masters must be"),
        (changed(masters=[["farmer"]] * 4), "masters must be"),
        (changed(plan={}), "plan must be a list"),
        (changed(plan=["comb"] * 1201), "1200 at most"),
        (changed(plan=["dance"]), "order 1 of the plan cannot be read"),
        (changed(plan=["comb", 5]), "order 2 of the plan cannot be read"),
    ],
)
def test_bad_islands_fail_without_a_crash(task, quick, tmp_path, data, why):
    if why == "tiles of height 5":
        rows = [text.split() for text in data["map"]]
        rows[4][7] = "5g"
        data = changed(map=[" ".join(cells) for cells in rows])
    verdict = judged(tmp_path, data)
    assert (verdict["passed"], verdict["reward"]) == (False, 0.0)
    assert why in verdict["summary"]
    assert not (tmp_path / "replay.json").exists()


def test_a_missing_island_and_a_link_fail(task, tmp_path):
    grade = sys.modules["grade"]
    grade.main(tmp_path / "island.json", tmp_path)
    assert "missing" in (tmp_path / "verdict.json").read_text()
    (tmp_path / "island.json").symlink_to(WORKSPACE / "example.json")
    grade.main(tmp_path / "island.json", tmp_path)
    assert "not an ordinary file" in (tmp_path / "verdict.json").read_text()


def test_the_page_plays_this_island_and_starts_it_again(task):
    design = sys.modules["islands"].read_design(WORKSPACE / "example.json")
    with task.DesignedServer(design, 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        at = f"http://127.0.0.1:{server.server_port}/api/"

        def post(what, data):
            request = urllib.request.Request(at + what, json.dumps(data).encode(), method="POST")
            with urllib.request.urlopen(request, timeout=10) as answer:
                return json.load(answer)

        first = json.load(urllib.request.urlopen(at + "view", timeout=10))["state"]
        assert first["tiles"]["E6"] == [3, "rock", "tower", 0]
        assert post("order", {"name": "comb"})["view"]["state"]["timber"] == first["timber"] + 1
        assert post("reset", {"seed": 5})["state"] == first
        server.shutdown()


def test_the_film_shows_both_games(task, quick, tmp_path):
    from PIL import Image

    design = sys.modules["islands"].read_design(WORKSPACE / "example.json")
    task.film(design, tmp_path / "duel.gif")
    with Image.open(tmp_path / "duel.gif") as film:
        assert film.n_frames > 24
