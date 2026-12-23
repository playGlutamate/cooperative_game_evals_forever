from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parents[1] / "environment"
RECORDS = sorted((TASK / "records").glob("*.txt"))
ROM = (ENVIRONMENT / "rom" / "dendrology_battle.gba").read_bytes()


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def built():
    """For the tests that play. A contributor may not have built the emulator, but CI has to."""
    if not any((ENVIRONMENT / "emulator" / "build").glob("libgba_host.*")) and not os.environ.get("CI"):
        pytest.skip("build the emulator first")


@pytest.fixture(scope="module")
def game():
    """The two programs, with the names that they have in the task's images."""
    before = {name: sys.modules.get(name) for name in ("gba", "clock")}
    load("gba", ENVIRONMENT / "dendrology_battle" / "emulator.py")
    clock = load("clock", TASK / "task" / "workspace" / "clock.py")
    grader = load("speedrun_grade", TASK / "task" / "verifier" / "grade.py")
    for name, module in before.items():
        sys.modules.pop(name)
        if module:
            sys.modules[name] = module
    return clock, grader


@pytest.mark.parametrize("file", RECORDS, ids=lambda f: f.stem)
def test_a_record_is_as_fast_as_its_name_says(built, game, tmp_path, file):
    _, grader = game
    name = re.fullmatch(r"(\d{4})_[A-Za-z0-9-]+", file.stem)
    assert name, "name it like 1150_your-github-name.txt"
    verdict = grader.grade(file, ROM, tmp_path)
    assert verdict.metrics["outcome"] == "won"
    assert verdict.metrics["frames"] == int(name[1])
    assert verdict.passed
    replay = json.loads((tmp_path / "replay.json").read_text())
    assert replay["outcome"] == "won"
    assert replay["steps"][-1]["state"] == {"frame": int(name[1])}
    assert replay["initial_state"]["frame"] > 100, "the picture before the battle appears is blank"
    assert {step["action"]["name"] for step in replay["steps"]} > {"B"}, "the presses are shown"
    assert len(list((tmp_path / "frames").glob("*.png"))) == len(replay["steps"]) + 1


def test_the_buttons_are_named_in_order(game):
    clock, grader = game
    assert grader.pressed(clock.read_run("9 B\n1 -\n2 A\n2 DOWN+A\n3 -")) == "B A A+DOWN"
    assert grader.pressed(clock.read_run("9 -")) == "wait"


def test_what_happens_after_the_win_is_ignored(built, game):
    clock, _ = game
    held = clock.read_run(RECORDS[0].read_text())
    won = clock.play(ROM, held)
    assert clock.play(ROM, [*held, *clock.read_run("50 START+A")]) == won


@pytest.mark.parametrize(
    ("text", "outcome"),
    [("1 -\n", "not over"), ("21 B\n", "not over"), ("2 A\n10 -\n" * 1600, "lost")],
)
def test_a_run_without_a_win_scores_nothing(built, game, tmp_path, text, outcome):
    (tmp_path / "run.txt").write_text(text)
    verdict = game[1].grade(tmp_path / "run.txt", ROM, tmp_path)
    assert (verdict.passed, verdict.reward, verdict.metrics["outcome"]) == (False, 0.0, outcome)
    assert json.loads((tmp_path / "replay.json").read_text())["outcome"] == "lost"


def test_the_longest_run_leaves_few_pictures(built, game, tmp_path):
    (tmp_path / "run.txt").write_text("20000 -\n")
    game[1].grade(tmp_path / "run.txt", ROM, tmp_path)
    assert len(list((tmp_path / "frames").glob("*.png"))) < 220


@pytest.mark.parametrize(
    ("data", "why"),
    [
        (None, "missing"),
        (b"", "empty"),
        (b"# nothing\n\n", "empty"),
        (b"0 A\n", "empty"),
        (b"A 4\n", "line 1 is not"),
        (b"4 A B\n", "line 1 is not"),
        (b"-4 A\n", "line 1 is not"),
        (b"4 -\n1e3 A\n", "line 2 is not"),
        (b"9999999 A\n", "line 1 is not"),
        (b"4 a\n", "the buttons are"),
        (b"4 A+\n", "the buttons are"),
        (b"4 NONE\n", "the buttons are"),
        (b"20001 A\n", "at most 20000 frames"),
        (b"1 A\n" * 20001, "bytes"),
        (b"\xff\xfe", "not plain text"),
    ],
)
def test_bad_runs_are_refused(game, tmp_path, data, why):
    if data is not None:
        (tmp_path / "run.txt").write_bytes(data)
    verdict = game[1].grade(tmp_path / "run.txt", ROM, tmp_path)
    assert (verdict.passed, verdict.reward) == (False, 0.0)
    assert why in verdict.summary


def test_a_link_is_refused(game, tmp_path):
    (tmp_path / "run.txt").symlink_to(RECORDS[0])
    assert "ordinary file" in game[1].grade(tmp_path / "run.txt", ROM, tmp_path).summary
