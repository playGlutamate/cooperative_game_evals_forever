"""Plays every question with the game's own rules and compares the boards, tile by tile."""

from __future__ import annotations

import json
from pathlib import Path

from carrot_count_sheep.engine import FLOOR, Board, move

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject

QUESTIONS = Path(__file__).resolve().parent / "questions.json"
SUBMISSION = Path("/submission/answers.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 100_000
MOVES = {"U": "up", "D": "down", "L": "left", "R": "right"}


def read_board(rows: list[str]) -> Board:
    cells = {(x, y): symbol for y, row in enumerate(rows) for x, symbol in enumerate(row)}
    [carrot] = [at for at, symbol in cells.items() if symbol == "@"]
    sheep = {at: int(symbol) for at, symbol in cells.items() if symbol.isdigit()}
    grid = tuple("".join(FLOOR if c == "@" or c.isdigit() else c for c in row) for row in rows)
    return Board(grid, sheep, (carrot,), countdown=3, next_needed=3)


def draw(board: Board) -> list[str]:
    rows = [list(row) for row in board.grid]
    for (x, y), value in board.sheep.items():
        rows[y][x] = str(value)
    [(x, y)] = board.players
    rows[y][x] = "@"
    return ["".join(row) for row in rows]


def play(question: JsonObject) -> Board:
    board = read_board(question["board"])
    for letter in question["moves"]:
        board = move(board, MOVES[letter])
    return board


def read_answers(path: Path) -> JsonObject:
    """No readable file means no answers."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        return {}
    try:
        answers = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        return {}
    return answers if isinstance(answers, dict) else {}


def compare(answer: object, expected: list[str]) -> str:
    """What is wrong with an answer, or an empty text if it is right. Never says where."""
    if answer is None:
        return "no answer"
    if not isinstance(answer, list) or not all(isinstance(row, str) for row in answer):
        return "not a list of rows"
    if [len(row) for row in answer] != [len(row) for row in expected]:
        return "the board has the wrong size"
    wrong = sum(
        a != b for mine, right in zip(answer, expected, strict=True) for a, b in zip(mine, right, strict=True)
    )
    return f"{wrong} tile(s) wrong" if wrong else ""


def grade(path: Path) -> Verdict:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    answers = read_answers(path)
    checks: list[Check] = []
    for question in questions:
        problem = compare(answers.get(question["id"]), draw(play(question)))
        checks.append(Check(f"question {question['id']}", not problem, problem or "right"))
    right = sum(check.passed for check in checks)
    return Verdict(
        passed=right == len(checks),
        reward=round(right / len(checks), 3),
        summary=f"{right} of {len(checks)} boards right",
        checks=tuple(checks),
        metrics={"right": right, "answered": sum(c.detail != "no answer" for c in checks)},
    )


def main() -> None:
    (OUTPUT / "verdict.json").write_text(canonical_json(grade(SUBMISSION).to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
