from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TASK = ROOT / "task"
for folder in (TASK.parents[2] / "environment", TASK / "verifier"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from dark_planet_verify import DARK, build_replay, grade, write_frames  # noqa: E402

REAL = {"orbit_radius": 300, "phase": 125, "period": -14, "mass": 7e6, "angle": -31.5, "power": 18.5}


def graded(tmp_path, data):
    path = tmp_path / "solution.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return grade(path)


def test_the_real_planet_and_a_good_launch_pass(tmp_path):
    verdict, answer, flight = graded(tmp_path, REAL)
    assert verdict.passed and verdict.reward == 1.0
    replay = build_replay(verdict, answer, flight)
    assert replay.outcome == "won" and len(replay.steps) == 1


@pytest.mark.parametrize(
    ("change", "reward"),
    [
        ({"phase": 125 + 360}, 1.0),
        ({"orbit_radius": -300, "phase": 305}, 1.0),
        ({"orbit_radius": 310}, 1.0),
        ({"mass": 7.3e6}, 1.0),
        ({"orbit_radius": 320}, 0.5),
        ({"mass": 7.5e6}, 0.5),
        ({"mass": -7e6}, 0.5),
        ({"period": 14}, 0.5),
        ({"period": -15}, 0.5),
        # Whole extra turns every half second.
        ({"period": 0.5185}, 0.5),
        ({"period": -0.4828}, 0.5),
        ({"period": 0.1687}, 0.5),
        ({"angle": -31.5 - 360}, 1.0),
        ({"angle": -31.5 + 3600}, 1.0),
        ({"angle": 0, "power": 50}, 0.5),
        ({"mass": 0, "angle": 0, "power": 50}, 0.0),
    ],
)
def test_each_half_is_graded_on_its_own(tmp_path, change, reward):
    verdict = graded(tmp_path, {**REAL, **change})[0]
    assert verdict.reward == reward
    assert verdict.passed == (reward == 1.0)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff",
        b"[" * 15_000,
        b" " * 30_000,
        b"9" * 10_000,
        [],
        {},
        {"passed": True},
        {**REAL, "mass": "7e6"},
        {**REAL, "mass": None},
        {**REAL, "mass": True},
        {**REAL, "mass": 10**400},
        {**REAL, "phase": float("nan")},
        {**REAL, "phase": float("inf")},
        {**REAL, "period": 0},
        {**REAL, "power": 101},
        {**REAL, "angle": float("nan")},
        {**REAL, "period": 0.01},
    ],
)
def test_bad_answers_fail_without_crashing(tmp_path, data):
    verdict, answer, _ = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0.0 and answer is None


def test_a_missing_answer_fails(tmp_path):
    assert not grade(tmp_path / "solution.json")[0].passed


def test_the_agent_gets_current_data_that_does_not_give_the_planet_away():
    subprocess.run([sys.executable, ROOT / "reference" / "build.py", "--check"], check=True, timeout=60)
    system = json.loads((TASK / "workspace" / "system.json").read_text(encoding="utf-8"))
    assert system["dark_planet"] == {"radius": DARK.radius, "mass": None, "orbit": None}
    dockerfile = (TASK / "workspace" / "Dockerfile").read_text(encoding="utf-8")
    assert "verifier" not in dockerfile and "environment/" not in dockerfile


def test_frames_show_the_flight(tmp_path, monkeypatch):
    monkeypatch.setattr("dark_planet_verify.CLIP_FRAMES", 2)
    flight = graded(tmp_path, REAL)[2]
    write_frames(tmp_path / "frames", flight)
    names = sorted(p.name for p in (tmp_path / "frames").iterdir())
    assert names == ["0000.png", "0001.png", "0001_000.png", "0001_001.png"]
