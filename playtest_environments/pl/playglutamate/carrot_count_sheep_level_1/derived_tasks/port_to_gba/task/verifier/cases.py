"""The levels and buttons we try, and what the real game does with them."""

from __future__ import annotations

import random
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from carrot_count_sheep.env import LEVEL_1, CarrotCountSheepEnv

from interfaces.environment import Action
from interfaces.serialization import JsonObject

SEED = 20_261
RANDOM_LEVELS, RANDOM_PRESSES = 24, 40
MAX_SHEEP = 20  # the biggest number that has a tile
MOVES = ("up", "down", "left", "right")
LETTERS = {"U": "up", "D": "down", "L": "left", "R": "right", "Z": "undo", "X": "restart"}
LEVEL_1_WIN = "URURRRULULDDULLDLDRRR"

# The shortest win of this one takes 341 moves.
MARATHON = """; countdown=2
......##........
..##......####..
....######......
##......##..####
######s1##......
##....s2##P.....
............##..
@.....####......
"""
MARATHON_WIN = (
    "URRRRRDRRUUULLUURRUULLLDLLULLDDRDRRDULLULUURRDRRURRRDDLLDDRDRDDLLULLULLDDRURRRDRRUUULLUURRUULLLD"
    "LLULLDDRDRRDDUULLULUURRDRRURRRDDLLDDRDRDDLLULLLDLLURURLDDRURUDLLURDRRRDRRUUULLUURRUULLLDLLULLDDR"
    "DRRDULLULUURRDRRURRRDDLLDDRDRDDLLULLRRDRRUUULLUURRUULLLDLLULLDDRDRRDDLLDRRUUULLULUURRDRRURRRDDLL"
    "DDRDRDDLLULLULLDRRRLUUULLULUURRDRRURRRDDLLDDRDRDDLLUU"
)

# Small levels made for one rule each, with moves that show it.
BY_HAND = {
    "pushing_and_merging": (
        ("@.s1s2..\n", "RRR"),
        ("@.s1s2s3##\n", "RRRR"),
        ("@.s9s9..\n", "RRRLLR"),
        ("@.s1~~\n", "RR"),
        ("@.s1\n..s2\n....\n", "RDRURD"),
        ("..s1s2s3@.\n", "LLLL"),
        ("@.\ns4\ns5\ns6\n..\n", "DDDD"),
        ("####\n..@.\n##s7\n##s8\n", "DDLRU"),
    ),
    "pen_and_countdown": (
        ("; countdown=1\n@.s1P...\n", "RRR"),
        ("; countdown=2\n@.s1s2P...\n", "RRRR"),
        ("; countdown=2\n@.s2s1P...\n", "RRL"),
        ("; countdown=2\n@.s1s1P...\n", "RRL"),
        ("; countdown=9\n..@.s9P.P.\n", "RRRR"),
        ("@.P.s3\n", "RRR"),
        ("; countdown=1\n@.s1P.\n....s2\nP.....\n", "RRDDULRR"),
        ("; countdown=3\n@.s1s2s3P.\n", "RRRRR"),
        ("; countdown=2\n@.s1s1s2P.\n", "RRRRR"),
    ),
    "undo_and_restart": (
        ("; countdown=2\n@.s1s1P...\n", "RRZRRZZZZR"),
        ("@.s1s2s3##\n", "RRZZZRXZR"),
        ("@.s1##\n......\n", "DRLLZZ"),
        ("@.s1....\n........\n", "RRXZR"),
        ("; countdown=1\n@.s1P...\n", "RRRRZRXR"),
    ),
}


@dataclass(frozen=True, slots=True)
class Case:
    """`level` is None for the level that the submitted ROM came with."""

    check: str
    level: str | None
    presses: tuple[str, ...]
    states: tuple[JsonObject, ...]
    """What the game shows before the first press and after each one."""


def game(level: str | None) -> CarrotCountSheepEnv:
    if level is None:
        return CarrotCountSheepEnv()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "level.txt"
        file.write_text(level, encoding="ascii")
        return CarrotCountSheepEnv(file)


def case(check: str, level: str | None, presses: Iterable[str]) -> Case:
    env, presses = game(level), tuple(presses)
    states = [env.view()]
    for name in presses:
        env.step(Action(name))
        states.append(env.view())
    return Case(check, level, presses, tuple(states))


def random_level(rng: random.Random) -> str:
    width, height = rng.randint(3, 8), rng.randint(3, 8)
    room = width * height
    cells = ["@.", *["P."] * rng.choice((1, 1, 1, 2))]
    cells += [
        f"s{rng.choice((1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9))}" for _ in range(rng.randint(2, 3 + room // 8))
    ]
    cells += rng.choices(("..", "##", "~~"), (6, 1, 1), k=max(0, room - len(cells)))
    rng.shuffle(cells)
    rows = ["".join(cells[y * width : (y + 1) * width]) for y in range(height)]
    setting = rng.choice(("", f"; countdown={rng.randint(1, 9)}\n"))
    return setting + "\n".join(rows) + "\n"


def random_presses(rng: random.Random, level: str, count: int) -> list[str]:
    """Mostly moves that push something, some undos, and no sheep too big to draw."""
    env, presses = game(level), []
    while len(presses) < count:
        if rng.random() < 0.15:
            name = rng.choice(("undo", "undo", "undo", "undo", "restart"))
        else:
            before, pushes, changes, moved = env.state(), [], [], []
            for move in MOVES:
                after = env.step(Action(move))
                moved += [move] * after.changed
                if any(value > MAX_SHEEP for _, _, value in after.state["sheep"]):
                    pass
                elif after.state["sheep"] != before["sheep"]:
                    pushes.append(move)
                elif after.changed:
                    changes.append(move)
                env.load_state(before)
            blocked = [m for m in MOVES if m not in moved] if rng.random() < 0.1 else []
            name = rng.choice(blocked or (pushes if pushes and rng.random() < 0.7 else changes) or ["undo"])
        env.step(Action(name))
        presses.append(name)
    return presses


def all_cases() -> list[Case]:
    level_1 = LEVEL_1.read_text(encoding="ascii")
    win = [LETTERS[m] for m in LEVEL_1_WIN]
    cases = [case("shipped_level", None, win), case("level_replaced", MARATHON, ["up", "right"])]
    for check, tries in BY_HAND.items():
        cases += [case(check, level, (LETTERS[m] for m in moves)) for level, moves in tries]
    rng = random.Random(SEED)
    levels = [level_1, *(random_level(rng) for _ in range(RANDOM_LEVELS))]
    cases += [case("random_levels", level, random_presses(rng, level, RANDOM_PRESSES)) for level in levels]
    marathon = [LETTERS[m] for m in MARATHON_WIN]
    cases.append(case("long_game", MARATHON, [*marathon, *["undo"] * (len(marathon) + 1)]))
    return cases
