import itertools
import json
import random
import statistics
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
# Other tasks have a `jail.py` too, so the name is given back once this grader has its own.
BEFORE = sys.modules.pop("jail", None)
sys.path.insert(0, str(HERE))

import learners  # noqa: E402
from learners import LEARNERS, share_won, worm_verify  # noqa: E402
from strange import LONGEST, PHASES, Tactics, Worm, fight  # noqa: E402
from study import FIRST_WORMS, NOTED_WORMS  # noqa: E402
from worm_rules import BUDGET, PASS, SEEDS, TESTS  # noqa: E402

del sys.modules["jail"]
if BEFORE:
    sys.modules["jail"] = BEFORE

PLAIN = Tactics().to_json()


@pytest.fixture
def teach(monkeypatch):
    """One lesson with a learner given as a function."""

    def run(act, seed=5):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, asked):
                return act(json.loads(json.dumps(asked)))

        monkeypatch.setattr(worm_verify, "Player", Player)
        return worm_verify.teach(seed)

    return run


def test_a_fight_depends_on_nothing_but_its_arguments():
    for seed in range(10):
        worm, tactics = Worm.random(random.Random(seed)), Tactics(1, 5, 2, 1, 0, 0)
        assert fight(worm, tactics, seed) == fight(worm, tactics, seed)
        assert worm == Worm.random(random.Random(seed))


def test_every_worm_has_one_soft_phase():
    for seed in range(50):
        worm = Worm.random(random.Random(seed))
        assert sorted(worm.soft) == [0.0, 0.35, 1.0]
        assert len(worm.lasts) == len(worm.reach) == len(PHASES)


def test_practice_costs_its_steps_and_stops_at_the_budget(teach):
    asked_for = []

    def act(asked):
        asked_for.append(asked)
        return {"practise": PLAIN} if asked["steps_left"] else {"choose": PLAIN}

    lesson = teach(act)
    assert not lesson.problem
    assert asked_for[0] == {"steps_left": BUDGET, "last": None}
    assert asked_for[-1]["steps_left"] == 0
    assert sum(p["steps"] for p in lesson.practice) == BUDGET
    for before, after in itertools.pairwise(asked_for):
        assert after["steps_left"] == before["steps_left"] - after["last"]["steps"]
        assert set(after["last"]) == {"tactics", "won", "steps", "broken_off"}
    assert [p["broken_off"] for p in lesson.practice[:-1]] == [False] * (len(lesson.practice) - 1)


def test_nobody_practises_without_steps(teach):
    lesson = teach(lambda asked: {"practise": PLAIN})
    assert "no steps are left" in lesson.problem
    assert lesson.chosen == Tactics()


@pytest.mark.parametrize(
    "answer",
    [
        None, 5, "choose", [], {}, {"choose": {}}, {"choose": None}, {"fly": PLAIN},
        {"choose": PLAIN, "practise": PLAIN}, {"practise": PLAIN | {"extra": 1}},
        {"choose": PLAIN | {"rest_strike": 2}}, {"choose": PLAIN | {"rest_strike": True}},
        {"choose": PLAIN | {"rest_distance": float("nan")}}, {"choose": PLAIN | {"rest_distance": -1}},
        {"choose": PLAIN | {"rest_distance": 10**400}}, {"choose": PLAIN | {"rest_distance": "4"}},
    ],
)  # fmt: skip
def test_nonsense_ends_the_lesson_with_plain_tactics(teach, answer):
    lesson = teach(lambda asked: answer)
    assert lesson.problem
    assert (lesson.chosen, lesson.practice) == (Tactics(), [])


def test_what_was_practised_does_not_change_the_fights_that_count(teach):
    chosen = {"choose": Tactics(1, 5, 5, 1, 0, 0).to_json()}
    at_once = teach(lambda asked: chosen)
    later = teach(lambda asked: chosen if asked["last"] else {"practise": PLAIN})
    assert (at_once.won, len(at_once.practice), len(later.practice)) == (later.won, 0, 1)


def test_the_mark_lies_between_careless_and_planned():
    """On a part of the open worms; `learners.py` has the whole table."""
    means = {
        name: statistics.fmean(share_won((name, seed)) for seed in range(100_000, 100_200))
        for name in LEARNERS
    }
    solution = means.pop("studied, picks each test (the solution)")
    assert solution > PASS
    assert all(mean < PASS for mean in means.values())
    assert means["fixed numbers, no practice"] < 0.3


def test_the_solution_never_studied_what_it_is_measured_with():
    studied = {*FIRST_WORMS, *NOTED_WORMS}
    assert not studied & set(learners.SEEDS)
    assert len(set(SEEDS)) == len(SEEDS) == 240
    assert all(2**44 <= seed < 2**48 for seed in SEEDS)
    assert len(learners.WORMS) == len(NOTED_WORMS)


def test_the_verdict_counts_fights():
    good, bad = worm_verify.Lesson(won=TESTS), worm_verify.Lesson(won=0, problem="it crashed")
    verdict = worm_verify.summarise([good] * 64 + [bad] * 36)
    assert (verdict.passed, verdict.reward) == (True, 0.64)
    assert not worm_verify.summarise([good] * 63 + [bad] * 37).passed
    assert "36 lessons went wrong" in verdict.summary


def test_the_prompt_tells_the_truth():
    text = (HERE / "task/instruction.md").read_text()
    for words in (
        f"{BUDGET} steps of practice",
        f"at least {PASS}",
        f"meets {len(SEEDS)} worms",
        f"fight {TESTS} times",
    ):
        assert words in text
    assert LONGEST > BUDGET
    copied = [line.split()[1] for line in (HERE / "task/workspace/Dockerfile").read_text().splitlines()
              if line.startswith("COPY")]  # fmt: skip
    assert not [
        path for path in copied if "solution" in path or "verifier" in path or "reference_bot" in path
    ]
