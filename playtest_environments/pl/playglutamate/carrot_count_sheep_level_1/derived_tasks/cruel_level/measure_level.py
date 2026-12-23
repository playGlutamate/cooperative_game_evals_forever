"""Find the shortest win of a level without Docker: `uv run python <this file> <level.txt>`.

With a C++ compiler this is the grader's own program. Without one it is the same search in Python, which gives
up earlier.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ENVIRONMENT = TASK.parents[1] / "environment"
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from carrot_count_sheep.engine import DIRECTIONS, Board, move, parse_level  # noqa: E402

SOURCE = TASK / "task" / "workspace" / "judge.cpp"
PROGRAM = TASK / "judge.local.bin"
COMPILERS = ("g++", "clang++", "c++")
MAX_BYTES, MAX_SIDE, MAX_SHEEP = 1024, 8, 4
MAX_POSITIONS = 400_000  # about ten seconds


class LevelError(ValueError):
    """Something the author of a level can fix."""


def build() -> Path | None:
    """The grader's program, built once. None without a compiler that manages it."""
    if PROGRAM.is_file() and PROGRAM.stat().st_mtime >= SOURCE.stat().st_mtime:
        return PROGRAM
    fresh = PROGRAM.with_name(f"judge.{os.getpid()}.local.bin")
    for compiler in filter(None, map(shutil.which, COMPILERS)):
        done = subprocess.run([compiler, "-std=c++20", "-O2", "-o", fresh, SOURCE], capture_output=True)
        if done.returncode == 0:
            fresh.replace(PROGRAM)
            return PROGRAM
    return None


def read(file: Path) -> Board:
    data = file.read_bytes()
    if len(data) > MAX_BYTES or not data.isascii():
        raise LevelError(f"a level is plain text of at most {MAX_BYTES} bytes")
    try:
        board = parse_level(data.decode("ascii"))
    except ValueError as error:
        raise LevelError(str(error)) from error
    if board.width > MAX_SIDE or board.height > MAX_SIDE:
        raise LevelError(f"a level is at most {MAX_SIDE} by {MAX_SIDE} cells")
    if len(board.players) != 1:
        raise LevelError("a level has one carrot")
    if len(board.sheep) > MAX_SHEEP:
        raise LevelError(f"a level has at most {MAX_SHEEP} sheep")
    if not 1 <= board.countdown <= 9:
        raise LevelError("countdown is from 1 to 9")
    return board


def shortest(start: Board, limit: int = MAX_POSITIONS) -> int:
    layer, seen, moves = [start], set(), 0
    while layer:
        moves, following = moves + 1, []
        for now in layer:
            for way in DIRECTIONS:
                after = move(now, way)
                if after.won:
                    return moves
                key = (after.players, frozenset(after.sheep.items()), after.next_needed)
                # Every number still needed takes a sheep of its own.
                if after.lost or key in seen or len(after.sheep) < after.next_needed:
                    continue
                seen.add(key)
                following.append(after)
        if len(seen) > limit:
            raise LevelError(
                "this level is too large for the search in Python. Install a C++ compiler, such as g++"
            )
        layer = following
    raise LevelError("the level cannot be won")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    file = Path(sys.argv[1])
    try:
        board = read(file)
        if program := build():
            answer = json.loads(subprocess.run([program, file], capture_output=True, text=True).stdout)
            if "problem" in answer:
                raise LevelError(answer["problem"])
            moves = answer["moves"]
        else:
            moves = shortest(board)
    except (OSError, LevelError) as error:
        sys.exit(f"cannot measure this: {error}")
    print(json.dumps({"moves": moves}))


if __name__ == "__main__":
    main()
