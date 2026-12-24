"""The world of the worm, the grader and the agent's own looks, without Docker."""

import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
SOLUTION = TASK / "task/solution/numbers.json"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def world():
    return load("crawl", TASK / "task/shared/crawl.py")


@pytest.fixture(scope="module")
def verify(world):
    load("hidden", TASK / "task/verifier/hidden.py")
    module = load("worm_verify", TASK / "task/verifier/verify.py")
    del sys.modules["hidden"]
    return module


@pytest.fixture(scope="module")
def solution():
    return json.loads(SOLUTION.read_text("utf-8"))


@pytest.fixture
def workspace(tmp_path):
    """The files as the Dockerfile lays them out."""
    for line in (TASK / "task/workspace/Dockerfile").read_text("utf-8").splitlines():
        if line.startswith("COPY"):
            *sources, target = line.split()[1:]
            for source in map(REPOSITORY.joinpath, sources):
                shutil.copyfile(source, tmp_path / (source.name if target == "./" else target))
    return tmp_path


def look(workspace, *args):
    command = [sys.executable, "look.py", *args]
    return subprocess.run(command, cwd=workspace, capture_output=True, encoding="utf-8", timeout=120)


def test_a_life_is_the_same_every_time_and_the_look_changes_nothing(world, solution):
    track = []
    assert world.crawl(solution, 5) == world.crawl(solution, 5, track)
    assert len(track) == world.STEPS
    assert {lives(world, solution, seed)[0][7] for seed in range(60)} == set(range(6))  # each joint, or none


def lives(world, numbers, seed):
    track = []
    world.crawl(numbers, seed, track)
    return track


def test_a_limp_joint_is_never_pulled_aside(world, solution):
    for seed in range(20):
        track = lives(world, solution, seed)
        limp = track[0][7]
        if limp < world.JOINTS:
            assert abs(track[-1][3][limp]) < 0.01
        assert all(abs(angle) <= world.BEND + 0.01 for step in track for angle in step[3])


def test_a_stiff_worm_stays_and_a_turned_world_changes_nothing(world):
    """The ground only pushes back: without movement of the joints there is none of the body."""
    assert world._slide(1.0, 2.0, 0.3, [0.1] * 5, [0.0] * 5) == (1.0, 2.0, 0.3)
    joints, turns = [0.3, -0.2, 0.5, 0.1, -0.4], [0.1, 0.5, -0.3, 0.2, 0.4]
    x, y, facing = world._slide(0.0, 0.0, 0.0, joints, turns)
    a, b, turned = world._slide(0.0, 0.0, 1.0, joints, turns)
    assert math.isclose(turned - 1.0, facing)
    assert math.isclose(a, x * math.cos(1) - y * math.sin(1), abs_tol=1e-12)
    assert math.isclose(b, x * math.sin(1) + y * math.cos(1), abs_tol=1e-12)


def grade(verify, tmp_path, text):
    file = tmp_path / "numbers.json"
    file.write_text(text, "utf-8")
    return verify.grade(file)


@pytest.mark.parametrize(
    "text",
    [
        "", "{}", "null", "[]", "[1, 2]", "[" * 100_000, json.dumps([0] * 108), json.dumps([0] * 110),
        json.dumps([0] * 108 + ["1"]), json.dumps([0] * 108 + [True]), json.dumps([0] * 108 + [None]),
        json.dumps([0] * 108 + [math.nan]), json.dumps([0] * 108 + [math.inf]), json.dumps([0] * 108 + [1e7]),
        json.dumps([0] * 108 + [10**400]), json.dumps([0] * 108 + [[1]]),
        json.dumps([0] * 109) + " " * 200_000,
    ],
)  # fmt: skip
def test_what_is_no_worm_gets_a_verdict(verify, tmp_path, text):
    verdict, shown = grade(verify, tmp_path, text)
    assert (verdict.passed, verdict.reward, shown) == (False, 0.0, None)
    assert "numbers.json" in verdict.summary


def test_a_missing_file_and_a_link_are_no_worm(verify, tmp_path):
    assert "missing" in verify.grade(tmp_path / "numbers.json")[0].summary
    (tmp_path / "numbers.json").symlink_to(SOLUTION)
    assert "missing" in verify.grade(tmp_path / "numbers.json")[0].summary


def test_the_solution_passes_and_a_worm_that_lies_still_gets_nothing(verify, tmp_path, solution):
    verdict, shown = grade(verify, tmp_path, json.dumps(solution))
    assert verdict.passed and verdict.reward == 1.0
    assert len(shown["lives"]) == verify.SHOWN and len(shown["lives"][0]["steps"]) == 200
    # The largest numbers that are allowed do no harm either.
    for value in (0, 1e6, -1e6):
        verdict, _ = grade(verify, tmp_path, json.dumps([value] * 109))
        assert not verdict.passed and verdict.reward < 0.1


def test_the_hidden_lives_cannot_be_guessed_or_found(verify, workspace):
    assert len(set(verify.LIVES)) == len(verify.LIVES) == 600
    assert all(2**40 < seed < 2**63 for seed in verify.LIVES)
    names = sorted(p.name for p in workspace.iterdir())
    assert names == ["crawl.py", "look.py", "numbers.json"]
    text = "".join(p.read_text("utf-8") for p in workspace.iterdir())
    assert not any(str(seed) in text for seed in verify.LIVES)
    assert set(json.loads((workspace / "numbers.json").read_text("utf-8"))) == {0}


def test_a_look_scores_draws_and_remembers(workspace, world, solution):
    (workspace / "good.json").write_text(json.dumps(solution), "utf-8")
    assert "numbers.json: 0.0" in look(workspace).stdout
    said = look(workspace, "good.json").stdout
    mean = sum(world.crawl(solution, seed) for seed in range(1, 301)) / 300
    assert f"good.json: {mean:.2f} bites in a life" in said and "2 looks" in said
    assert len((workspace / "looks.jsonl").read_text("utf-8").splitlines()) == 2
    picture = (workspace / "look.png").read_bytes()
    width, height, size = (int.from_bytes(picture[at : at + 4]) for at in (16, 20, 33))
    assert len(zlib.decompress(picture[41 : 41 + size])) == height * (1 + 3 * width)
    story = look(workspace, "good.json", "--seed", "3").stdout
    assert "Life 3. Joint 1 of 5 is limp" in story and "It ate" in story
    (workspace / "good.json").write_text("[1]", "utf-8")
    assert "is not a list of 109 numbers" in look(workspace, "good.json").stderr


def test_the_pages_name_the_real_numbers(verify, world):
    text = " ".join((TASK / "task/instruction.md").read_text("utf-8").split())
    assert f"**You pass with {verify.NEEDED:g} or more.**" in text
    assert f"list of exactly {world.NUMBERS} numbers" in text and f"{len(verify.LIVES)} hidden lives" in text
    readme = (TASK / "README.md").read_text("utf-8")
    assert re.search(rf"at least {verify.NEEDED:g} bites", readme)


# --- Watching a worm learn: `core.cli train teach_a_worm` and the page


@pytest.fixture(scope="module")
def crawl_page(world):
    before = list(sys.path)
    module = load("worm_page", TASK / "watch/crawl_page.py")
    yield module
    sys.path[:] = before


def train(folder, *more):
    script = TASK / "training/train_and_watch.py"
    command = [sys.executable, script, "--quick", "--out", folder, *more]
    return subprocess.run(command, capture_output=True, encoding="utf-8", timeout=120, check=True).stdout


def told(folder):
    return [json.loads(line) for line in (folder / "rounds.jsonl").read_text("utf-8").splitlines()]


def numbers_of(lines):
    return [line["numbers"] for line in lines if line["kind"] == "round"]


def test_a_training_that_goes_on_finds_the_same_worm(tmp_path):
    train(tmp_path / "whole", "--rounds", "3")
    train(tmp_path / "parts", "--rounds", "1")
    half = told(tmp_path / "parts")
    # A round that was cut off leaves lines that do not count.
    with (tmp_path / "parts/rounds.jsonl").open("a", encoding="utf-8") as file:
        file.write('{"kind": "stop"}\n')
    assert "Going on after round 1" in train(tmp_path / "parts", "--rounds", "3")
    whole, parts = told(tmp_path / "whole"), told(tmp_path / "parts")
    assert [line["kind"] for line in half] == ["start", "round", "round", "test"]
    assert numbers_of(whole) == numbers_of(parts) and len(numbers_of(whole)) == 4
    assert parts[0]["rounds"] == 3 and not any(line["kind"] == "stop" for line in parts)
    best = max(numbers_of(whole), key=lambda one: next(x["score"] for x in whole if x.get("numbers") == one))
    assert json.loads((tmp_path / "whole/numbers.json").read_text("utf-8")) == best


def test_a_new_training_keeps_the_old_one(tmp_path):
    train(tmp_path / "worm")
    train(tmp_path / "worm", "--new", "--seed", "1")
    assert numbers_of(told(tmp_path / "worm")) != numbers_of(told(tmp_path / "worm-1"))


def test_the_command_finds_the_trainer_and_the_page():
    from core.training import trainers

    course = trainers()["teach_a_worm"]
    assert course.script == TASK / "training/train_and_watch.py"
    assert course.page == TASK / "watch/crawl_page.py"


def test_the_lives_on_the_page_are_those_of_the_simulator(crawl_page, world, solution, tmp_path):
    (tmp_path / "worm.json").write_text(json.dumps(solution), "utf-8")
    source = crawl_page.OneWorm(tmp_path / "worm.json")
    with crawl_page.CrawlServer(source, 0) as server:
        first, shown = server.lives(4242, 1)["worms"]
    track = lives(world, solution, 4242)
    assert first["limp"] == shown["limp"] == track[0][7]
    assert first["steps"][0] == shown["steps"][0], "the same place and the same first fruit"
    assert len(shown["steps"]) == world.STEPS
    for step, (x, y, facing, joints, food_x, food_y, eaten, _) in zip(shown["steps"], track):
        ends = [[round(a, 2), round(b, 2)] for a, b in world.shape(x, y, facing, joints)]
        assert step == {"body": ends, "food": [round(food_x, 2), round(food_y, 2)], "eaten": eaten}


def test_a_file_that_is_no_worm_is_refused(crawl_page, tmp_path):
    for text in ("[1, 2]", "{}", json.dumps([math.nan] * 109), json.dumps([True] * 109)):
        (tmp_path / "worm.json").write_text(text, "utf-8")
        with pytest.raises(ValueError, match="not a list of 109 numbers"):
            crawl_page.OneWorm(tmp_path / "worm.json")


def test_the_page_follows_a_training_and_a_changed_file(crawl_page, solution, tmp_path):
    train(tmp_path / "worm")
    training = crawl_page.WormTraining(tmp_path / "worm")
    news = training.news()
    assert [line["kind"] for line in news["lines"]] == ["start", "round", "round", "test"]
    assert training.news(news["next"], news["run"])["lines"] == []
    further = news["lines"][-1]["further"]
    assert further.startswith("uv run python -m core.cli train teach_a_worm --rounds 60 --out ")
    file = tmp_path / "worm.json"
    file.write_text(json.dumps([0] * 109), "utf-8")
    worm = crawl_page.OneWorm(file)
    before = worm.news()
    assert worm.news(before["next"], before["run"])["lines"] == []
    file.write_text(json.dumps(solution), "utf-8")
    os.utime(file, (1, 1))
    after = worm.news(before["next"], before["run"])
    assert after["from"] == 0 and after["lines"][-1]["score"] > 1.2 > before["lines"][-1]["score"]


def test_the_page_needs_nothing_from_outside(crawl_page):
    page = crawl_page.page()
    assert "<script src" not in page and "<link" not in page
    assert "class Burrow" in page and "Clip.record" in page
    assert "connect-src 'self'" in page


def test_a_search_says_how_to_see_its_worm(tmp_path):
    script, out = TASK / "training/search.py", tmp_path / "my worm.json"
    command = [sys.executable, script, "--minutes", "0", "--workers", "1", "--out", out]
    said = subprocess.run(
        command, cwd=TASK, capture_output=True, encoding="utf-8", timeout=120, check=True
    ).stdout
    page = Path("watch/crawl_page.py")
    assert said == f'See it crawl: uv run python "{page}" "{out}"\n'
