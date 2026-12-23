from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parents[1] / "environment"
sys.path[:0] = [str(ENVIRONMENT), str(TASK / "task" / "workspace")]

import measure  # noqa: E402

RECORDS = sorted((TASK / "records").glob("*.json"))
EXAMPLE = {
    "start": [800, 300],
    "angle": 110,
    "power": 25,
    "seconds": 8,
    "planets": [{"x": 640, "y": 260, "radius": 40, "mass": 1500000, "look": "rose"}],
}


def load_grader():
    """By path: other tasks also have a `grade.py`."""
    spec = importlib.util.spec_from_file_location("heart_grade", TASK / "task" / "verifier" / "grade.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


grade = load_grader()


def write(tmp_path, data):
    file = tmp_path / "heart.json"
    file.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return file


def changed(**new):
    return {**EXAMPLE, **new}


def with_planet(**new):
    return changed(planets=[{**EXAMPLE["planets"][0], **new}])


def test_the_heart_is_where_the_instruction_says():
    heart = measure.outline()
    xs, ys = [x for x, _ in heart], [y for _, y in heart]
    assert heart[0] == (800, 300)
    assert (round(min(xs)), round(max(xs)), round(max(ys))) == (480, 1120, 740)
    assert round(max(ys) - min(ys)) == 578
    # Not 0: the points of two equal lines, 2 units apart, need not meet.
    assert measure.measure((*heart, heart[0])).distance < 0.5


def test_the_example_in_the_instruction_is_real(tmp_path):
    text = (TASK / "task" / "instruction.md").read_text(encoding="utf-8")
    assert json.loads(re.search(r"```json\n(.*?)```", text, re.DOTALL)[1]) == EXAMPLE
    found = measure.measure(measure.draw(measure.read_drawing(write(tmp_path, EXAMPLE))).path)
    said = json.loads(re.search(r'^\{"distance".*\}$', text, re.MULTILINE)[0])
    assert said == {k: round(getattr(found, k), 3) for k in said}


def test_half_a_heart_and_a_scribble_are_far_off():
    heart = measure.outline()
    half = measure.measure(tuple(heart[: len(heart) // 2]))
    assert half.trail < 0.01 < 50 < half.heart
    rows = [(x, y) for y in range(160, 741, 80) for x in ((480, 1120) if y % 160 else (1120, 480))]
    scribble = measure.measure(tuple(rows))
    assert scribble.distance > grade.PASS_DISTANCE * 5


def judged(path):
    drawing = measure.read_drawing(RECORDS[0])
    return grade.judge(drawing, measure.measure(tuple(path)))


def test_a_mean_would_forgive_a_hole_or_a_tail_but_the_rules_do_not():
    heart = [*measure.outline(), (800.0, 300.0)]
    tail = [*heart, (800.0, 440.0)]
    there_and_back = [*heart, (800.0, 370.0), (800.0, 300.0)]
    for path in (heart[50:], heart[25:-25], tail, there_and_back):
        verdict = judged(path)
        assert verdict.metrics["distance"] < grade.PASS_DISTANCE
        assert (verdict.passed, verdict.reward) == (False, 0.2)
        assert "a hole or a tail" in verdict.summary
    assert judged(heart).passed


def test_a_slow_part_counts_no_more_than_a_fast_one():
    fast, slow = [(0.0, 0.0), (100.0, 0.0)], [(x / 10, 0.0) for x in range(1001)]
    assert len(measure.even(fast)) == len(measure.even(slow)) == 51


@pytest.mark.parametrize("file", RECORDS, ids=lambda f: f.stem)
def test_a_record_is_as_close_as_its_name_says(file):
    name = re.fullmatch(r"(\d\.\d\d)_[A-Za-z0-9-]+", file.stem)
    assert name, "name it like 1.80_your-github-name.json"
    found = measure.measure(measure.draw(measure.read_drawing(file)).path)
    assert f"{found.distance:.2f}" == name[1]
    assert found.distance <= grade.PASS_DISTANCE
    assert found.is_whole


def test_the_reference_passes_and_can_be_watched(tmp_path, monkeypatch):
    monkeypatch.setattr(grade, "CLIP_FRAMES", 2)
    grade.main(TASK / "task" / "solution" / "heart.json", tmp_path)
    verdict = json.loads((tmp_path / "verdict.json").read_text())
    assert verdict["passed"]
    assert 0.5 < verdict["reward"] < 1
    replay = json.loads((tmp_path / "replay.json").read_text())
    assert (replay["outcome"], len(replay["steps"])) == ("won", 1)
    assert sorted(f.name for f in (tmp_path / "frames").iterdir()) == [
        "0000.png",
        "0001.png",
        "0001_000.png",
        "0001_001.png",
    ]


def test_a_poor_drawing_fails_but_can_be_watched(tmp_path, monkeypatch):
    monkeypatch.setattr(grade, "CLIP_FRAMES", 1)
    grade.main(write(tmp_path, EXAMPLE), tmp_path)
    verdict = json.loads((tmp_path / "verdict.json").read_text())
    assert not verdict["passed"]
    assert 0 < verdict["reward"] < 0.1
    assert json.loads((tmp_path / "replay.json").read_text())["outcome"] == "lost"


@pytest.mark.parametrize(
    ("data", "why"),
    [
        ("", "not valid JSON"),
        ("[" * 9000, "not valid JSON"),
        ("[]", "must have exactly"),
        (" " * 20000, "more than 16384 bytes"),
        (changed(extra=1), "must have exactly"),
        (changed(start=[800]), "start must be"),
        (changed(start=[800, "300"]), "start: y must be a number"),
        (changed(start=[640, 260]), "starts inside planet 1"),
        (changed(angle=True), "angle must be a number"),
        (changed(angle=10**400), "angle must be a number"),
        (changed(power=float("nan")), "power must be a number"),
        (changed(power=101), "power must be a number"),
        (changed(seconds=float("inf")), "seconds must be a number"),
        (changed(seconds=0), "seconds must be a number"),
        (changed(seconds=24), "drifts too far away"),
        (changed(angle=165, power=10), "hits a planet"),
        (changed(planets={}), "planets must be a list"),
        (changed(planets=[1]), "planet 1 must have exactly"),
        (changed(planets=EXAMPLE["planets"] * 2), "planets 1 and 2 overlap"),
        (changed(planets=EXAMPLE["planets"] * 13), "at most 12"),
        (with_planet(mass=-1), "mass must be a number"),
        (with_planet(mass=16_000_001), "mass must be a number"),
        (with_planet(radius=11), "radius must be a number"),
        (with_planet(x=1601), "x must be a number"),
        (with_planet(look="cheese"), "look must be one of"),
        (with_planet(look=["rose"]), "look must be one of"),
    ],
)
def test_bad_drawings_fail_without_a_crash(tmp_path, data, why):
    grade.main(write(tmp_path, data), tmp_path)
    verdict = json.loads((tmp_path / "verdict.json").read_text())
    assert (verdict["passed"], verdict["reward"]) == (False, 0.0)
    assert why in verdict["summary"]
    assert not (tmp_path / "replay.json").exists()


def test_a_missing_drawing_and_a_link_fail(tmp_path):
    grade.main(tmp_path / "heart.json", tmp_path)
    assert "missing" in (tmp_path / "verdict.json").read_text()
    (tmp_path / "heart.json").symlink_to(RECORDS[0])
    grade.main(tmp_path / "heart.json", tmp_path)
    assert "not an ordinary file" in (tmp_path / "verdict.json").read_text()


def test_a_drawing_can_be_measured_from_the_command_line():
    done = subprocess.run(
        [sys.executable, TASK / "measure_drawing.py", RECORDS[0]], capture_output=True, text=True, check=True
    )
    assert json.loads(done.stdout)["distance"] <= grade.PASS_DISTANCE
