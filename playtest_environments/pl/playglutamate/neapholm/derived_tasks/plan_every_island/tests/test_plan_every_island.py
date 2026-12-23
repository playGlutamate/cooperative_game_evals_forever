from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())


@pytest.fixture
def verify(monkeypatch):
    """The grader's modules, taken away again afterwards: other tasks have a `jail` of their own."""
    names = ("jail", "hidden_islands", "planner_verify")
    for name in names:
        monkeypatch.delitem(sys.modules, name, raising=False)
    for folder in (ENVIRONMENT, TASK / "verifier"):
        monkeypatch.syspath_prepend(str(folder))
    import planner_verify

    yield planner_verify
    for name in names:
        sys.modules.pop(name, None)


def printed(verify, output, problem=""):
    return verify.Printed(
        output if isinstance(output, bytes) else json.dumps(output).encode() + b"\n", problem
    )


@pytest.mark.parametrize(
    ("output", "plan"),
    [
        (b'["sleep"]\n', ["sleep"]),
        (b'["comb"]\n["sleep"]\n', ["sleep"]),
        (b'["comb"]\n["sleep"', ["comb"]),
        (b'["comb"]', None),
        (b"", None),
        (b"\n", None),
        (b"\xff\xfe\n", None),
        (b"[" * 100_000 + b"\n", None),
        (b"1" * 10_000 + b"\n", None),
        (b'{"people": 99}\n', None),
        (b"NaN\n", None),
    ],
)
def test_the_last_complete_line_is_the_plan(verify, output, plan):
    assert verify.read_plan(output) == plan


def test_a_plan_can_be_too_long(verify):
    assert verify.read_plan(json.dumps(["comb"] * 1201).encode() + b"\n") is None


def test_impossible_and_unreadable_orders_are_skipped(verify):
    plan = ["comb", "field A1", None, 5, "", "comb \ud800", "win", "field D5 E5", ["sleep"], "sleep"]
    kept = verify.carry_out(6, printed(verify, plan))
    assert kept.skipped == 8 and [s.action.name for s in kept.steps[:3]] == ["comb", "sleep", "sleep"]
    assert not kept.problem


def test_a_stopped_program_keeps_the_plan_it_has_printed(verify):
    kept = verify.carry_out(6, printed(verify, ["comb"], "its time was up"))
    assert not kept.problem and kept.steps[0].action.name == "comb"
    assert verify.carry_out(6, printed(verify, b"", "its time was up")).problem == "its time was up"


def test_the_known_good_plan_of_the_other_task_counts(verify):
    calls = json.loads(
        (TASK.parents[1] / "hold_the_island/task/solution/actions.json").read_text(encoding="utf-8")
    )
    plan = [order for call in calls for order in call["arguments"]["orders"]]
    kept = verify.carry_out(6, printed(verify, plan))
    assert (kept.people, kept.nights, kept.skipped) == (47, 24, 0)


@pytest.mark.parametrize("output", [b"", b"[]\n", b'["win"]\n', json.dumps(["comb"] * 1200).encode() + b"\n"])
def test_lazy_programs_fail_with_a_verdict(verify, output):
    verdict, recording = verify.grade(lambda question: verify.Printed(output, ""))
    assert not verdict.passed and verdict.reward < 0.2
    json.dumps([verdict.to_json(), recording.to_json()], allow_nan=False)


def test_the_program_is_shown_the_island_and_not_the_seed(verify):
    seen = []
    verify.grade(lambda question: seen.append(question) or verify.Printed(b"", ""))
    assert len(seen) == len(verify.SEEDS) == len(set(seen))
    assert all(q.endswith(b"\n") and q.count(b"\n") == 1 for q in seen)
    assert not any(str(seed).encode() in q for seed, q in zip(verify.SEEDS, seen, strict=True))
    assert set(json.loads(seen[0])) == set(verify.Neapholm().state())


def test_only_plain_files_are_installed(verify, tmp_path):
    source, target = tmp_path / "planner", tmp_path / "jail"
    with pytest.raises(verify.Refused, match="missing"):
        verify.install(source, target)
    source.mkdir()
    with pytest.raises(verify.Refused, match=r"planner\.py"):
        verify.install(source, target)
    (source / "planner.py").write_text("")
    try:
        (source / "seeds").symlink_to(TASK / "verifier" / "hidden_islands.py")
    except OSError:
        pytest.skip("this system does not let us make links")
    verify.install(source, target)
    assert [p.name for p in target.iterdir()] == ["planner.py"]


def test_the_example_program_answers():
    game = json.dumps({"nights": [[1, ""]] * 3}) + "\n"
    example = TASK / "workspace" / "planner" / "planner.py"
    done = subprocess.run([sys.executable, example], input=game, capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout) == ["sleep"] * 3


def test_the_hidden_islands_stay_hidden():
    dockerfile = (TASK / "workspace" / "Dockerfile").read_text(encoding="utf-8")
    assert "verifier" not in dockerfile and "solution" not in dockerfile and "baselines" not in dockerfile


def test_a_pass_never_comes_with_a_lost_game(verify):
    def kept(people):
        return verify.Kept(people, 24, 0, 0, "", ())

    goal = verify.GOAL
    lost = verify.summarise([kept(goal - 1)] * 12)
    assert not lost.passed and not lost.checks[-1].passed
    assert verify.summarise([kept(goal), *[kept(goal - 1)] * 11]).passed
    assert not verify.summarise([kept(40), *[kept(0)] * 11]).passed
