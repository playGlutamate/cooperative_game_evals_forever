import json
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path[:0] = [str(ENVIRONMENT), str(TASK / "verifier"), str(TASK / "solution")]

import predict_verify  # noqa: E402
from predict_verify import compare, draw, grade, play  # noqa: E402
from simulate import simulate  # noqa: E402

FILE = TASK / "shared" / "questions.json"
QUESTIONS = json.loads(FILE.read_text(encoding="utf-8"))
RIGHT = {q["id"]: simulate(q["board"], q["moves"]) for q in QUESTIONS}


@pytest.fixture
def graded(tmp_path, monkeypatch):
    monkeypatch.setattr(predict_verify, "QUESTIONS", FILE)

    def run(answers):
        file = tmp_path / "answers.json"
        file.write_bytes(answers if isinstance(answers, bytes) else json.dumps(answers).encode())
        return grade(file)

    return run


def test_two_simulators_written_apart_agree():
    for question in QUESTIONS:
        assert draw(play(question)) == RIGHT[question["id"]], question["id"]


def test_each_board_shows_what_the_readme_says():
    ends = [play(q) for q in QUESTIONS]
    assert [b.penned for b in ends] == [(), (), (), (), (), (), (3,), (), (3, 2, 1), (3,)]
    assert [b.lost for b in ends].index(True) == 7 and [b.won for b in ends].index(True) == 8
    assert [len(q["moves"]) for q in QUESTIONS][8:] == [25, 45]


def test_all_right_passes_and_every_question_counts_by_itself(graded):
    verdict = graded(RIGHT)
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    half = graded({key: RIGHT[key] for key in "12345"})
    assert (half.passed, half.reward, half.summary) == (False, 0.5, "5 of 10 boards right")
    assert [c.detail for c in half.checks] == ["right"] * 5 + ["no answer"] * 5


def test_guesses_that_skip_the_rules_get_almost_nothing(graded):
    assert graded({q["id"]: q["board"] for q in QUESTIONS}).reward == 0
    only_walking = {}
    for question in QUESTIONS:
        bare = [re.sub("[1-9]", ".", row) for row in question["board"]]
        only_walking[question["id"]] = simulate(bare, question["moves"])
    # The first two boards have no sheep, so these are the two that walking alone can answer.
    assert graded(only_walking).reward == 0.2


@pytest.mark.parametrize(
    "answers", [b"", b"{", b"[]", b"[" * 100_000, b"\xff", b"x" * 200_000, {}, {"1": None}]
)
def test_unreadable_answers_score_nothing(graded, answers):
    verdict = graded(answers)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


@pytest.mark.parametrize("answer", ["#", 1, [1], ["##"], [["#"]], {}, True])
def test_a_malformed_answer_costs_only_its_own_question(graded, answer):
    verdict = graded({**RIGHT, "4": answer})
    assert verdict.reward == 0.9 and not verdict.checks[3].passed


def test_a_link_is_not_followed(tmp_path):
    real, link = tmp_path / "real.json", tmp_path / "answers.json"
    real.write_text(json.dumps(RIGHT), encoding="utf-8")
    link.symlink_to(real)
    assert predict_verify.read_answers(link) == {}


def test_the_number_of_wrong_tiles_is_told():
    assert compare(["#1", "##"], ["#2", "#."]) == "2 tile(s) wrong"


def test_the_example_in_the_prompt_is_true():
    text = (TASK / "instruction.md").read_text(encoding="utf-8")
    start, end = re.findall(r"```\n(#.*?)\n```", text, re.DOTALL)
    moves = re.search(r"with the moves `(\w+)`", text)[1]
    assert simulate(start.split("\n"), moves) == end.split("\n")
    assert draw(play({"board": start.split("\n"), "moves": moves})) == end.split("\n")
    assert json.loads(re.search(r"```json\n(.*?)```", text, re.DOTALL)[1]) == {"0": end.split("\n")}


def test_the_agent_gets_the_questions_and_nothing_else():
    copied = [
        line for line in (TASK / "workspace" / "Dockerfile").read_text("utf-8").splitlines() if "COPY" in line
    ]
    assert len(copied) == 1 and copied[0].endswith("questions.json /workspace/questions.json")
