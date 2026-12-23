import importlib.util
import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
TASK = HERE / "task"
RUNS = TASK / "workspace" / "pictures"
TRUTH = json.loads((TASK / "verifier" / "truth.json").read_text())


def load(path):
    spec = importlib.util.spec_from_file_location(f"what_went_wrong_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


grader = load(TASK / "verifier" / "grade.py")
solver = load(TASK / "solution" / "read_pictures.py")


@pytest.fixture
def grade(tmp_path):
    def run(answer):
        text = answer if isinstance(answer, str) else json.dumps(answer)
        (tmp_path / "answer.json").write_text(text)
        return grader.grade(tmp_path)

    return run


def test_the_solution_reads_the_pictures_and_solves_every_run(grade):
    """It gets only the agent's folder, so the task can be solved from what the agent has."""
    verdict = grade(solver.solve(RUNS))
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    script = (TASK / "solution" / "solve.sh").read_text() + (
        TASK / "solution" / "read_pictures.py"
    ).read_text()
    assert not any(run["order"] in script for run in TRUTH.values())


def with_endings(orders):
    """The best that somebody can do who knows nothing but these orders: the same ending for all."""
    return [{n: {"order": o, "ended_by": word} for n, o in orders.items()} for word in ("worm", "husk")]


def test_shortcuts_do_not_work(grade):
    _, facts = solver.read(RUNS)
    files = {run: sorted((RUNS / run).glob("*.jpg")) for run in TRUTH}

    def by(value):
        return {run: "".join(sorted("ABCDEFG", key=lambda x: value(run, x))) for run in TRUTH}

    light = {(f.parent.name, f.stem): np.asarray(Image.open(f)).mean() for fs in files.values() for f in fs}
    size = {(f.parent.name, f.stem): f.stat().st_size for fs in files.values() for f in fs}
    shortcuts = {
        "names": by(lambda run, x: x),
        "file size": by(lambda run, x: size[run, x]),
        "brightness": by(lambda run, x: light[run, x]),
        "the dial, from the first morning": by(lambda run, x: (facts[run]["clocks"][x] - 0.3) % 1),
        "how much is in the bag": by(lambda run, x: len(facts[run]["bags"][x])),
        "fewer hearts": by(lambda run, x: -facts[run]["hearts"][x]),
        "less food": by(lambda run, x: -facts[run]["food"][x]),
    }
    for name, orders in shortcuts.items():
        for both in (orders, {run: order[::-1] for run, order in orders.items()}):
            # Even with every ending given away.
            told = {run: {"order": both[run], "ended_by": TRUTH[run]["ended_by"]} for run in TRUTH}
            assert grade(told).metrics["runs_solved"] <= 1, name
            for answer in with_endings(both):
                assert grade(answer).reward < 0.6, name


def test_guessing_earns_little(grade):
    rng = random.Random(4)
    words = ("bloom", "worm", "husk", "rootling", "ember", "fall", "hunger")
    guesses = [
        {run: {"order": "".join(rng.sample("ABCDEFG", 7)), "ended_by": rng.choice(words)} for run in TRUTH}
        for _ in range(200)
    ]
    verdicts = [grade(guess) for guess in guesses]
    assert sum(v.reward for v in verdicts) / 200 < 0.2
    assert max(v.metrics["runs_solved"] for v in verdicts) <= 1


def test_the_pictures_tell_nothing_beside_what_they_show():
    letters = [f"{x}.jpg" for x in "ABCDEFG"]
    for run in TRUTH:
        files = sorted((RUNS / run).iterdir())
        assert [f.name for f in files] == letters
        for file in files:
            with Image.open(file) as image:
                assert image.size == (576, 360)
                assert not image.getexif()
                assert set(image.info) <= {"jfif", "jfif_version", "jfif_unit", "jfif_density"}
    assert {p.name for p in (TASK / "workspace").iterdir()} == {"Dockerfile", "pictures"}


def test_near_misses_earn_part_of_the_reward(grade):
    swapped = {
        run: {**a, "order": a["order"][1] + a["order"][0] + a["order"][2:]} for run, a in TRUTH.items()
    }
    assert grade(swapped).passed
    assert 0.9 < grade(swapped).reward < 1
    backwards = {run: {**a, "order": a["order"][::-1]} for run, a in TRUTH.items()}
    assert (grade(backwards).passed, grade(backwards).reward) == (False, 0.4)
    wrong_end = {run: {**a, "ended_by": "fall"} for run, a in TRUTH.items()}
    assert (grade(wrong_end).passed, grade(wrong_end).reward) == (False, 0.6)
    assert grade(dict(list(TRUTH.items())[:6])).passed
    assert not grade(dict(list(TRUTH.items())[:5])).passed


@pytest.mark.parametrize(
    "answer",
    [
        "", "[]", "null", "{", "[" * 50_000, "x" * 100_000,
        '{"run_1": "CBFDEGA"}', '{"run_1": {"order": null}}',
        '{"run_1": {"order": "AAAAAAA", "ended_by": 5}}', '{"run_1": {"order": ["A"], "ended_by": {}}}',
        '{"run_9": {"order": "ABCDEFG", "ended_by": "worm"}}', '{"run_1": {}}',
    ],
)  # fmt: skip
def test_bad_answers_fail_without_a_crash(grade, answer):
    verdict = grade(answer)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


def test_a_missing_or_linked_answer_fails(tmp_path):
    assert not grader.grade(tmp_path).passed
    (tmp_path / "answer.json").symlink_to(TASK / "verifier" / "truth.json")
    assert not grader.grade(tmp_path).passed


def test_the_truth_is_what_happened_in_the_recorded_runs():
    """Plays the recorded actions again and chooses the same moments."""
    sys.path.insert(0, str(HERE / "render"))
    make_task = load(HERE / "render" / "make_task.py")
    for number, (_, seed) in enumerate(make_task.RUNS, 1):
        film = make_task.film_of(number)
        assert make_task.answer(film, make_task.shuffled(film, seed)) == TRUTH[f"run_{number}"]


def test_every_word_for_an_ending_is_explained():
    text = (TASK / "instruction.md").read_text()
    sys.path.insert(0, str(HERE / "render"))
    choose = load(HERE / "render" / "choose.py")
    assert all(f"| `{word}` |" in text for word in {"bloom", *choose.ENDINGS.values()})
