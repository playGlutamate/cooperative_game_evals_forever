"""Check or play a level, or find places for its rings: `uv run python <path to this file> --help`."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
PAGE, ENVIRONMENT = HERE.parent / "page", HERE.parent / "environment"
sys.path[:0] = [str(p) for p in (PAGE, ENVIRONMENT, REPOSITORY) if str(p) not in sys.path]

import shared_levels  # noqa: E402
from daily import NEVER, rings_along  # noqa: E402
from find_days import ANGLES, POWERS, ROOM, rings_threaded, room, worth_seeing  # noqa: E402
from perihelion.physics import STEPS_PER_SECOND, End, Level, Ring, fly  # noqa: E402
from perihelion.server import DEFAULT_PORT, HOST  # noqa: E402
from shared_levels import LevelError, Shared  # noqa: E402

THROWS = ANGLES.size * POWERS.size
FILE_NAME = re.compile(r"[a-z0-9][a-z0-9_]*\.txt")
# How many of the winning throws are measured. They come from the middle of the widest places first.
MEASURED = 12
# More winning throws than this, and a level may bore people.
EASY = 2000
# Lengths of flight to lay rings along, in seconds, and how many flights to look at.
LENGTHS = (14, 11, 8)
LOOKED_AT = 400

type Aim = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Search:
    """What a grid of throws found. `best` is the winning throw with the most room around it."""

    wins: int
    most: int
    never: tuple[int, ...]
    best: Aim | None
    room: int


@dataclass(frozen=True, slots=True)
class Course:
    rings: tuple[Ring, ...]
    win: Aim
    room: int


def _throws() -> tuple[np.ndarray, np.ndarray]:
    angle, power = np.meshgrid(ANGLES, POWERS, indexing="ij")
    return angle.ravel(), power.ravel()


def search(level: Level) -> Search:
    angle, power = _throws()
    done = rings_threaded(level, angle, power)
    count = done.sum(axis=0)
    won = (count == len(level.rings)).reshape(ANGLES.size, POWERS.size)
    # Winning throws whose neighbours in the grid win too have the most room.
    around = sum(np.roll(won, (i, j), (0, 1)).astype(int) for i in (-1, 0, 1) for j in (-1, 0, 1))
    order = np.argsort(-(around * won).ravel(), kind="stable")[: min(MEASURED, int(won.sum()))]
    measured = [(room(level, *aim), aim) for i in order if _wins(level, aim := (angle[i], power[i]))]
    most_room, best = max(measured, default=(0, None))
    never = tuple(int(i) for i in np.flatnonzero(~done.any(axis=1)))
    return Search(int(won.sum()), int(count.max()), never, best, most_room)


def _wins(level: Level, aim: Aim) -> bool:
    return fly(level, float(aim[0]), float(aim[1])).end is End.CLEARED


def rings_text(count: int) -> str:
    return "1 ring" if count == 1 else f"{count} rings"


def why_not(shared: Shared, found: Search) -> str:
    """What to change in a level that no throw of the grid wins."""
    if found.never:
        lines = " and ".join(str(shared.ring_lines[i]) for i in found.never)
        rings = "the ring on line" if len(found.never) == 1 else "the rings on lines"
        return f"none of them reaches {rings} {lines}. Move it to where comets pass"
    return (
        f"every ring can be reached, but not all in one flight: the best throw threads {found.most} of "
        f"{len(shared.level.rings)}. Move one closer to the path through the others"
    )


def report(file: Path, *, spoil: bool = False) -> None:
    shared = shared_levels.open_level(file)
    level = shared.level
    if file.resolve().is_relative_to(HERE):
        if file.resolve().parent != shared_levels.home(shared.by):
            folder = shared_levels.home(shared.by).relative_to(HERE).as_posix()
            raise LevelError(f"it says by={shared.by}, so it belongs in the folder {folder}")
        if not FILE_NAME.fullmatch(file.name):
            raise LevelError("name the file with small letters, digits and _ only, and .txt at the end")
    found = search(level)
    tip = ""
    if spoil and found.best:
        tip = f"\n     a win with room {found.room}: win angle={found.best[0]:g} power={found.best[1]:g}"
    if not shared.proven:
        if shared.win is None and not found.wins:
            raise LevelError(f"none of {THROWS:,} different throws wins it: {why_not(shared, found)}")
        if shared.win is None:
            raise LevelError(
                "somebody can win this, so win it yourself: `level.py play` then shows you the line to add"
                + tip
            )
        flight = fly(level, *shared.win)
        missed = f"its `win` line threads {len(flight.rings)} of {rings_text(len(level.rings))}"
        reason = (
            "Win it again"
            if found.wins
            else f"None of {THROWS:,} others wins either: {why_not(shared, found)}"
        )
        raise LevelError(f"{missed}. Did something move since? {reason}{tip}")
    assert shared.win is not None
    steady = room(level, *shared.win)
    if max(steady, found.room) < ROOM:
        raise LevelError(
            f"it takes luck, not a steady thumb: of 441 throws next to a win, {max(steady, found.room)} win "
            f"too, and it takes {ROOM}. Larger or fewer rings help{tip}"
        )
    print(f"ok   {level.title}, by {shared.by}")
    print(f"     {rings_text(len(level.rings))}, and your throw threads them all")
    print(f"     room for a thumb: {max(steady, found.room)} of 441 throws next to a win also win")
    print(
        f"     {found.wins} of {THROWS:,} different throws win. The game's own levels have 38, 19 and 8{tip}"
    )
    if found.wins > EASY:
        print(
            "     This may be too easy. Fewer throws win if the rings are smaller, or further from the start"
        )


def report_stray(file: Path) -> None:
    """A level in the wrong place would be merged, and then nobody would see it."""
    where = "<first two letters>/<your github name>/<level>.txt, with small letters"
    try:
        home = shared_levels.home(shared_levels.open_level(file).by).relative_to(HERE).as_posix()
        name = re.sub(r"[^a-z0-9]+", "_", file.stem.lower()).strip("_") or "level"
        where = f"{home}/{name}.txt"
    except LevelError:
        pass
    print(f"FAIL {file.relative_to(HERE).as_posix()}: nobody would see it here. Move it to {where}")


def lay(level: Level, aim: Aim) -> Course | None:
    """Rings along one flight, as many as fit, if a person can repeat it."""
    empty = replace(level, rings=(NEVER,))
    whole = fly(empty, *aim).path
    for seconds in LENGTHS:
        path = whole[: seconds * STEPS_PER_SECOND + 1]
        if len(path) <= seconds * STEPS_PER_SECOND and len(whole) > LENGTHS[-1] * STEPS_PER_SECOND:
            continue
        for wanted in (5, 4, 3):
            rings = rings_along(path, wanted, empty)
            if len(rings) < 3:
                continue
            made = replace(level, rings=rings)
            if _wins(made, aim) and (steady := room(made, *aim)) >= ROOM:
                return Course(rings, aim, steady)
    return None


def courses(level: Level, wanted: int) -> list[Course]:
    """Flights worth seeing, each thrown another way, with rings along them."""
    empty = replace(level, rings=(NEVER,))
    angle, power = _throws()
    order = np.random.default_rng(1).permutation(THROWS)[:LOOKED_AT]
    found: list[Course] = []
    for i in order:
        aim = float(angle[i]), float(power[i])
        if any(abs((aim[0] - c.win[0] + 180) % 360 - 180) < 15 for c in found):
            continue
        path = fly(empty, *aim).path[: LENGTHS[0] * STEPS_PER_SECOND]
        if len(path) < LENGTHS[-1] * STEPS_PER_SECOND or not worth_seeing(path):
            continue
        if course := lay(level, aim):
            found.append(course)
            if len(found) == wanted:
                break
    return found


def print_rings(file: Path, throw: Aim | None) -> None:
    level = shared_levels.open_level(file, need_rings=False).level
    if throw:
        aim = shared_levels.clean_aim(*throw)
        course = lay(level, aim)
        if course is None:
            raise LevelError(
                "no good places along that throw: it is short, leaves the picture, or is too hard to repeat"
            )
        found = [course]
    else:
        found = courses(level, 3)
        if not found:
            raise LevelError(
                "no throw makes a long flight that a person can repeat. Move a planet towards the middle, "
                "or give one more weight"
            )
    print(
        "Put one of these in your file, in place of its rings and its `win` line. Then move them as you like."
    )
    for number, course in enumerate(found, 1):
        print(f"\n; {number}")
        for ring in course.rings:
            print(f"ring x={ring.x:g} y={ring.y:g} size={ring.radius:g}")
        print(f"win angle={course.win[0]:g} power={course.win[1]:g}")


def play(file: Path, port: int) -> None:
    from perihelion_page import PageServer

    shared = shared_levels.open_level(file)
    names = {path.resolve(): name for name, path in shared_levels.shelf().items()}
    if file.resolve() not in names:
        raise LevelError(
            f"put it in {shared_levels.home(shared.by).relative_to(HERE.parent).as_posix()} first"
        )
    try:
        server = PageServer(port)
    except OSError as error:
        raise LevelError(f"cannot use port {port}: {error.strerror}. Try another with --port") from error
    with server:
        address = f"http://{HOST}:{server.server_port}/#level={names[file.resolve()]}"
        print(f"{shared.level.title} is at {address} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="level.py", description="Check or play a level, or lay its rings.")
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", help="prove that a person can win a level, or say why not")
    checking.add_argument("file", type=Path, nargs="*", help="default: every level here")
    checking.add_argument("--spoil", action="store_true", help="also print the easiest win")
    playing = commands.add_parser("play", help="play a level in the browser")
    playing.add_argument("file", type=Path)
    playing.add_argument("--port", type=int, default=DEFAULT_PORT)
    laying = commands.add_parser("rings", help="find good places for rings around your planets")
    laying.add_argument("file", type=Path)
    laying.add_argument("--throw", type=float, nargs=2, metavar=("ANGLE", "POWER"), help="along this flight")
    args = parser.parse_args(argv)
    files = (args.file or list(shared_levels.shelf().values())) if args.command == "check" else [args.file]
    ok = True
    if args.command == "check" and not args.file:
        for stray in shared_levels.strays():
            report_stray(stray)
            ok = False
    for file in files:
        try:
            if args.command == "check":
                report(file, spoil=args.spoil)
            elif args.command == "play":
                play(file, args.port)
            else:
                print_rings(file, tuple(args.throw) if args.throw else None)
        except (ValueError, OSError) as error:
            print(f"FAIL {file.name}: {error}")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
