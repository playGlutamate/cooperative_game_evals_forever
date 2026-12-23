"""Check, play or film a level: `uv run python <path to this file> --help`."""

from __future__ import annotations

import argparse
import sys
from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, replace
from functools import cache, lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENVIRONMENT = HERE.parent / "environment"
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
PAGE = HERE.parent / "page"
sys.path[:0] = [str(p) for p in (PAGE, ENVIRONMENT, REPOSITORY) if str(p) not in sys.path]

from carrot_count_sheep.engine import DIRECTIONS, PEN, SOLID, WALL, Board, Position, move, parse_level  # noqa: E402
from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, CarrotCountSheepEnv  # noqa: E402

from interfaces import Action, Replay, ReplayStep  # noqa: E402

COUNTDOWN = 3
MAX_COLUMNS, MAX_ROWS = 16, 12
# Enough for the first level of the game. The search then takes about ten seconds.
MAX_POSITIONS = 500_000
# What lies in this folder beside the levels.
OURS = ("README.md", "level.py", "six_ones.png")
LETTERS = {"up": "U", "down": "D", "left": "L", "right": "R"}

type Key = tuple[Position, tuple[tuple[Position, int], ...], int]


class LevelError(ValueError):
    """Something the author of a level can fix."""


class UnwinnableError(LevelError):
    """No order of moves wins."""


@dataclass(frozen=True, slots=True)
class Level:
    title: str
    author: str
    board: Board


@dataclass(frozen=True, slots=True)
class Solution:
    path: tuple[str, ...]
    traps: int
    """At how many steps of `path` another move would lose, or make a win impossible without undo."""

    @property
    def letters(self) -> str:
        return "".join(LETTERS[direction] for direction in self.path)


def read_level(text: str) -> Level:
    settings = {
        key.strip(): value.strip()
        for key, _, value in (
            line.lstrip("; ").partition("=") for line in text.splitlines() if line[:1] == ";"
        )
    }
    for name in ("title", "by"):
        if not settings.get(name):
            raise LevelError(f"add a line `; {name}=...` at the top")
    try:
        board = parse_level(text)
    except ValueError as error:
        raise LevelError(str(error)) from error
    pens = sum(row.count(PEN) for row in board.grid)
    if board.countdown != COUNTDOWN:
        raise LevelError(f"the countdown must be {COUNTDOWN}")
    if len(board.players) != 1 or pens != 1:
        raise LevelError(
            f"a level needs one carrot and one pen, and this has {len(board.players)} and {pens}"
        )
    if board.width > MAX_COLUMNS or board.height > MAX_ROWS:
        raise LevelError(f"a level can be at most {MAX_COLUMNS} tiles wide and {MAX_ROWS} high")
    return Level(settings["title"], settings["by"], board)


def open_level(file: Path) -> Level:
    try:
        return read_level(file.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise LevelError(f"there is no file at {file}") from error


def _key(board: Board) -> Key:
    return board.players[0], tuple(sorted(board.sheep.items())), board.next_needed


@cache
def _enough(values: tuple[int, ...], needed: int) -> bool:
    """Whether these sheep can still give every number down to 1. They can merge, but never split."""

    def fill(left: tuple[int, ...], number: int, missing: int) -> bool:
        if missing == 0:
            return number == 1 or fill(left, number - 1, number - 1)
        return any(
            fill(left[:i] + left[i + 1 :], number, missing - value)
            for i, value in enumerate(left)
            if value <= missing
        )

    return needed == 0 or fill(values, needed, needed)


@lru_cache
def _corners(grid: tuple[str, ...]) -> frozenset[Position]:
    """Tiles with something solid on two touching sides. A sheep never leaves one, except by the pen."""
    solid = [[cell in SOLID for cell in f"{WALL}{row}{WALL}"] for row in grid]
    edge = [True] * (len(grid[0]) + 2)
    solid = [edge, *solid, edge]
    return frozenset(
        (x - 1, y - 1)
        for y in range(1, len(grid) + 1)
        for x in range(1, len(grid[0]) + 1)
        if (solid[y][x - 1] or solid[y][x + 1])
        and (solid[y - 1][x] or solid[y + 1][x])
        and grid[y - 1][x - 1] != PEN
    )


def _hopeless(board: Board) -> bool:
    corners = _corners(board.grid)
    free = sorted(value for spot, value in board.sheep.items() if spot not in corners)
    return board.lost or not _enough(tuple(free), board.next_needed)


def solve(start: Board, limit: int = MAX_POSITIONS) -> Solution:
    """Nearest positions first, so the first win found is a shortest one.

    It leaves out only positions that have lost, or whose sheep outside the corners cannot count down.
    """
    if not _enough(tuple(sorted(start.sheep.values())), start.next_needed):
        raise LevelError("these sheep cannot make 3, 2 and 1, not even by merging")
    if _hopeless(start):
        raise UnwinnableError("this level cannot be won")
    first = _key(start)
    came_from: dict[Key, tuple[Key, str] | None] = {first: None}
    reached_by: dict[Key, list[Key]] = {first: []}
    winning: list[Key] = []
    path: tuple[str, ...] | None = None
    queue = deque([(first, start)])
    while queue:
        here, board = queue.popleft()
        for direction in DIRECTIONS:
            after = move(board, direction)
            if after is board or _hopeless(after):
                continue
            if after.won:
                winning.append(here)
                path = path or (*_path(came_from, here), direction)
                continue
            there = _key(after)
            if there not in came_from:
                if len(came_from) == limit:
                    raise LevelError(f"more than {limit:,} positions to search: make the level smaller")
                came_from[there] = (here, direction)
                reached_by[there] = []
                queue.append((there, after))
            reached_by[there].append(here)
    if path is None:
        raise UnwinnableError("this level cannot be won")
    alive = set(winning)
    while winning:
        for before in reached_by[winning.pop()]:
            if before not in alive:
                alive.add(before)
                winning.append(before)
    traps, board = 0, start
    for direction in path:
        others = [move(board, d) for d in DIRECTIONS if d != direction]
        traps += any(not other.won and _key(other) not in alive for other in others)
        board = move(board, direction)
    return Solution(path, traps)


def _why(start: Board) -> str:
    """What to change in a level that cannot be won."""
    if not _winnable(replace(start, sheep={}, next_needed=0)):
        return "the carrot cannot walk to the pen, even without any sheep"
    stuck = [
        f"sheep {value} in column {x + 1}, row {y + 1}"
        for (x, y), value in sorted(start.sheep.items())
        if not _winnable(replace(start, sheep={(x, y): 1}, next_needed=1))
    ]
    if stuck:
        return f"even with no other sheep around, the carrot cannot push {' or '.join(stuck)} to the pen"
    return (
        "each sheep could reach the pen alone, but not all of them in the order 3, 2, 1. Give them more room"
    )


def _winnable(board: Board) -> bool:
    try:
        solve(board)
    except UnwinnableError:
        return False
    return True


def prove(start: Board) -> Solution:
    """`solve`, with a hint for the author if the level cannot be won."""
    try:
        return solve(start)
    except UnwinnableError as error:
        raise UnwinnableError(f"{error}: {_why(start)}") from error


def _path(came_from: dict[Key, tuple[Key, str] | None], last: Key) -> tuple[str, ...]:
    path: list[str] = []
    while step := came_from[last]:
        last, direction = step
        path.append(direction)
    return tuple(reversed(path))


def home(author: str) -> Path:
    return HERE / author[:2].lower() / author.lower()


def community_levels() -> Iterator[Path]:
    # On Windows the pattern alone would also find Mine.TXT.
    yield from sorted(p for p in HERE.glob("*/*/*.txt") if p.suffix == ".txt")


def misplaced(file: Path) -> str | None:
    """Where a file in this folder has to go to appear in the game. None if it is there, or lies elsewhere."""
    file = file.resolve()
    if not file.is_relative_to(HERE):
        return None
    try:
        right = home(open_level(file).author) / f"{file.stem}.txt"
    except (LevelError, OSError, UnicodeDecodeError):
        found = file.suffix == ".txt" and len(file.relative_to(HERE).parts) == 3
        return (
            None
            if found
            else "Wrong folder. A level belongs in <first two letters>/<your github name>/<level>.txt"
        )
    # As text, because Windows takes Mine.TXT and mine.txt for the same path, and the game online does not.
    if str(file) == str(right):
        return None
    return f"Wrong folder or name. Move it to {right.relative_to(HERE).as_posix()}"


def strays() -> dict[Path, str]:
    """Files that somebody put here as a level, and that the game does not find."""
    found = {}
    for file in sorted(p for p in HERE.rglob("*") if p.is_file()):
        parts = file.relative_to(HERE).parts
        ours = (len(parts) == 1 and file.name in OURS) or parts[0] == "tests"
        ignored = file.suffix.lower() == ".gif" or any(p.startswith((".", "__")) for p in parts)
        if not ours and not ignored and (place := misplaced(file)):
            found[file] = place
    return found


def film(file: Path, path: tuple[str, ...]) -> Replay:
    env = CarrotCountSheepEnv(file)
    env.reset()
    start = env.view()
    steps = []
    for direction in path:
        action = Action(direction)
        env.step(action)
        steps.append(ReplayStep(action, env.view()))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), env.status(), {})


def report(file: Path, *, spoil: bool = False) -> None:
    level = open_level(file)
    solution = prove(level.board)
    if place := misplaced(file):
        raise LevelError(place)
    print(f"ok   {level.title}, by {level.author}")
    print(f"     shortest win: {len(solution.path)} moves" + (f", {solution.letters}" if spoil else ""))
    print(f"     at {solution.traps} of those moves, a wrong step ruins the level")


def play(file: Path, port: int) -> None:
    from carrot_page import PageServer

    level = open_level(file)
    try:
        server = PageServer(port, file)
    except OSError as error:
        raise LevelError(f"cannot use port {port}: {error.strerror}. Try another with --port") from error
    with server:
        print(f"{level.title} is at http://127.0.0.1:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="level.py", description="Check, play or film a level.")
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", help="prove that a level can be won, without saying how")
    checking.add_argument("file", type=Path, nargs="*", help="default: every level here")
    checking.add_argument("--spoil", action="store_true", help="also print a shortest win")
    playing = commands.add_parser("play", help="play a level in the browser")
    playing.add_argument("file", type=Path)
    playing.add_argument("--port", type=int, default=8000)
    filming = commands.add_parser("gif", help="film a shortest win")
    filming.add_argument("file", type=Path)
    filming.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    ok = True
    if args.command == "check":
        for file in args.file or sorted({*community_levels(), *strays()}):
            try:
                report(file, spoil=args.spoil)
            except (LevelError, OSError, UnicodeDecodeError) as error:
                print(f"FAIL {file.name}: {error}")
                ok = False
        return 0 if ok else 1
    try:
        if args.command == "play":
            play(args.file, args.port)
        else:
            from core.replay import build_gif

            solution = prove(open_level(args.file).board)
            args.output.write_bytes(build_gif(film(args.file, solution.path)))
            print(f"wrote {args.output}")
    except (LevelError, OSError, UnicodeDecodeError) as error:
        print(f"FAIL {args.file.name}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
