from __future__ import annotations

import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parents[1] / "environment"
sys.path[:0] = [str(ENVIRONMENT), str(TASK / "task" / "verifier")]

from carrot_count_sheep.engine import DIRECTIONS, load_level, move, parse_level  # noqa: E402
from grade import PASS_MOVES, grade, solve  # noqa: E402

RECORDS = sorted((TASK / "records").glob("*.txt"))


@pytest.fixture(scope="session")
def judge(tmp_path_factory):
    if shutil.which("g++") is None and not os.environ.get("CI"):
        pytest.skip("needs a C++ compiler, g++")
    built = tmp_path_factory.mktemp("judge") / "judge"
    source = TASK / "task" / "workspace" / "judge.cpp"
    subprocess.run(["g++", "-std=c++20", "-O2", "-o", built, source], check=True)
    return built


def shortest(board):
    """The same search, slowly, with the game's own rules."""
    layer, seen, moves = [board], set(), 0
    while layer:
        moves, following = moves + 1, []
        for now in layer:
            for way in DIRECTIONS:
                after = move(now, way)
                key = (after.players, frozenset(after.sheep.items()), after.next_needed)
                if after.won:
                    return moves
                if not after.lost and key not in seen:
                    seen.add(key)
                    following.append(after)
        layer = following
    return None


def random_level(rng):
    """Small and mostly open. Some numbers are split over two sheep, so that a win needs a merge."""
    width, height, countdown = rng.randint(4, 5), rng.randint(3, 4), rng.randint(1, 3)
    numbers = list(range(1, countdown + 1))
    if countdown > 1 and rng.random() < 0.5:
        whole = numbers.pop()
        part = rng.randint(1, whole - 1)
        numbers += [part, whole - part]
    cells = ["@.", *["P."] * rng.randint(1, 2), *(f"s{n}" for n in numbers)]
    cells += rng.choices(["..", "##", "~~"], (8, 1, 1), k=width * height - len(cells))
    rng.shuffle(cells)
    rows = ("".join(cells[y * width : (y + 1) * width]) for y in range(height))
    return f"; countdown={countdown}\n" + "\n".join(rows) + "\n"


def test_the_judge_agrees_with_the_game(judge, tmp_path):
    rng, wins, merges = random.Random(8), 0, 0
    file = tmp_path / "level.txt"
    for _ in range(800):
        text = random_level(rng)
        file.write_text(text)
        solution, _, problem = solve(file, judge)
        board = parse_level(text)
        expected = shortest(board)
        assert (len(solution) or None) == expected, text
        assert bool(problem) == (expected is None)
        if expected:
            wins += 1
            merges += len(board.sheep) > board.countdown
            assert grade(file, judge)[1].outcome == "won"
    assert wins >= 40
    assert merges >= 5


def test_a_level_with_too_many_positions_is_refused(judge, tmp_path):
    file = tmp_path / "level.txt"
    file.write_text(
        "; countdown=4\n@.............P.\n" + "................\n" * 5 + "..s1s1s1s1......\n" + ".." * 8
    )
    verdict, _ = grade(file, judge)
    assert not verdict.passed
    assert verdict.summary == "too many positions to check"


def test_level_1_is_not_cruel_enough(judge):
    verdict, _ = grade(ENVIRONMENT / "levels" / "level_01.txt", judge)
    assert (verdict.passed, verdict.metrics["moves"]) == (False, 21)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("", "8 by 8"),
        ("....\n", "one carrot"),
        ("@.@.P.\n", "one carrot"),
        ("@.P.\n", "cannot be won"),
        ("@...s1..P.\n....\n", "same length"),
        ("@.s1s1s1s1s1P.\n", "at most 4"),
        ("@." + ".." * 8 + "\n", "8 by 8"),
        ("@.\n" * 9, "8 by 8"),
        ("@.s0P.\n", "unknown cell"),
        ('@."<P.\n', "unknown cell"),
        ("; countdown=0\n@.P.\n", "N from 1 to 9"),
        ("; countdown=10\n@.P.\n", "N from 1 to 9"),
        ("; speed=9\n@.P.\n", "N from 1 to 9"),
        ("@.s1P.\n" + ";" * 2000, "at most 1024 bytes"),
        ("@.s1P.\nż", "at most 1024 bytes"),
    ],
)
def test_bad_levels_fail_without_a_crash(judge, tmp_path, text, problem):
    file = tmp_path / "level.txt"
    file.write_text(text, encoding="utf-8")
    verdict, replay = grade(file, judge)
    assert not verdict.passed
    assert replay is None
    assert problem in verdict.summary


def test_a_missing_level_or_a_link_fails(judge, tmp_path):
    link = tmp_path / "level.txt"
    assert "missing" in grade(link, judge)[0].summary
    link.symlink_to(RECORDS[0])
    assert "missing" in grade(link, judge)[0].summary


@pytest.mark.parametrize("file", RECORDS, ids=lambda f: f.stem)
def test_a_record_is_worth_what_its_name_says(judge, file):
    name = re.fullmatch(r"(\d{4})_[A-Za-z0-9-]+", file.stem)
    assert name, "name it like 0321_your-github-name.txt"
    verdict, replay = grade(file, judge)
    assert verdict.metrics.get("moves") == int(name[1]), verdict.summary
    assert verdict.passed, f"a record needs {PASS_MOVES} moves or more"
    assert replay.initial_state["countdown"] == load_level(file).countdown
    said = [step.message for step in replay.steps if step.message]
    assert said[0].startswith("The judge plays the shortest win")
    assert sum("goes into the pen" in words for words in said) == load_level(file).countdown


def test_without_a_compiler_the_search_in_python_agrees(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("measure_level", TASK / "measure_level.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "build", lambda: None)
    monkeypatch.setattr(sys, "argv", ["measure_level.py", str(RECORDS[0])])
    module.main()
    assert json.loads(capsys.readouterr().out)["moves"] == int(RECORDS[0].name[:4])
    file = tmp_path / "level.txt"
    for text, why in (
        ("@.P.\n", "cannot be won"),
        ("@.@.P.\n", "one carrot"),
        ("@.s1s1s1s1s1P.\n", "at most 4"),
        ("@." + ".." * 8 + "\n", "8 by 8"),
        ("; countdown=0\n@.P.\n", "from 1 to 9"),
        ("@.xxP.\n", "unknown cell"),
    ):
        file.write_text(text)
        monkeypatch.setattr(sys, "argv", ["measure_level.py", str(file)])
        with pytest.raises(SystemExit, match=why):
            module.main()
