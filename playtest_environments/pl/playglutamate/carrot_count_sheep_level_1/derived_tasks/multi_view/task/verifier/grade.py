"""Replay the submitted moves on the real level, and score the submitted map cell by cell."""

from __future__ import annotations

import json
from pathlib import Path

from carrot_count_sheep.engine import FLOOR, PEN, Board, load_level
from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, LEVEL_1, CarrotCountSheepEnv

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict

MOVES = {"U": "up", "D": "down", "L": "left", "R": "right"}
MAX_MOVES = 500
MAX_BYTES = 64 * 1024
WIN_WEIGHT, MAP_WEIGHT = 0.8, 0.2


def read_text(path: Path) -> str | None:
    """None unless it is an ordinary file. Links are refused: they could point at the verifier's own files."""
    if path.is_symlink() or not path.is_file():
        return None
    with path.open("rb") as file:
        return file.read(MAX_BYTES + 1).decode("utf-8", errors="replace")


def parse_moves(text: str | None) -> tuple[str, str]:
    """The moves, and what is wrong with them if they cannot be played."""
    if text is None:
        return "", "solution.txt is missing or is not an ordinary file"
    moves = "".join(text.split()).upper()
    if not moves:
        return "", "solution.txt is empty"
    if strange := sorted(set(moves) - set(MOVES)):
        return "", f"solution.txt may only contain U, D, L and R, but it has {strange[:5]}"
    if len(moves) > MAX_MOVES:
        return "", f"solution.txt has more than {MAX_MOVES} moves"
    return moves, ""


def true_map(board: Board) -> list[str]:
    rows = [list(row) for row in board.grid]
    for (x, y), value in board.sheep.items():
        rows[y][x] = str(value)
    for x, y in board.players:
        rows[y][x] = "@"
    return ["".join(row) for row in rows]


def score_map(text: str | None, truth: list[str]) -> tuple[dict[str, float], str]:
    """Shares of all cells, of the ground under them, and of the objects that are in the right place."""
    nothing = {"map_accuracy": 0.0, "terrain_accuracy": 0.0, "objects_found": 0.0}
    if text is None:
        return nothing, "map.txt is missing or is not an ordinary file"
    rows = [line.strip() for line in text.splitlines() if line.strip()]
    if len(rows) != len(truth) or any(len(row) != len(truth[0]) for row in rows):
        return nothing, f"map.txt must be {len(truth)} rows of {len(truth[0])} characters"
    pairs = [(a, b) for mine, real in zip(rows, truth, strict=True) for a, b in zip(mine, real, strict=True)]
    objects = [(a, b) for a, b in pairs if b == PEN or b == "@" or b.isdigit()]

    def ground(cell: str) -> str:
        return FLOOR if cell == "@" or cell.isdigit() else cell

    scores = {
        "map_accuracy": sum(a == b for a, b in pairs) / len(pairs),
        "terrain_accuracy": sum(ground(a) == ground(b) for a, b in pairs) / len(pairs),
        "objects_found": sum(a == b for a, b in objects) / len(objects),
    }
    return {name: round(value, 4) for name, value in scores.items()}, ""


def play(moves: str) -> Replay:
    env = CarrotCountSheepEnv()
    env.reset()
    initial = env.view()
    steps: list[ReplayStep] = []
    for letter in moves:
        if env.status() is not Status.PLAYING:
            break
        action = Action(MOVES[letter])
        env.step(action)
        steps.append(ReplayStep(action, env.view()))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), env.status())


def grade(submission: Path) -> tuple[Verdict, Replay | None]:
    moves, problem = parse_moves(read_text(submission / "solution.txt"))
    scores, map_problem = score_map(read_text(submission / "map.txt"), true_map(load_level(LEVEL_1)))
    replay = play(moves) if moves else None
    won = replay is not None and replay.outcome is Status.WON
    if replay is None:
        story = problem
    elif won:
        story = f"won after {len(replay.steps)} moves"
    elif replay.outcome is Status.LOST:
        story = f"lost on move {len(replay.steps)}: the wrong sheep went into the pen"
    else:
        story = f"the level was not won after {len(replay.steps)} moves"
    accuracy = scores["map_accuracy"]
    checks = (
        Check("solution.txt can be played", bool(moves), problem),
        Check("the moves win the level", won, story),
        Check("every map cell is right", accuracy == 1.0, map_problem or f"{accuracy:.0%} of cells"),
    )
    metrics = {**scores, "moves_submitted": len(moves), "moves_played": len(replay.steps) if replay else 0}
    reward = round(WIN_WEIGHT * won + MAP_WEIGHT * accuracy, 4)
    return Verdict(won, reward, f"{story}; map {accuracy:.0%} right", checks, metrics), replay


def main(submission: Path = Path("/submission"), output: Path = Path("/verdict")) -> None:
    verdict, replay = grade(submission)
    if replay is not None:
        (output / "replay.json").write_text(json.dumps(replay.to_json()), encoding="utf-8")
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
