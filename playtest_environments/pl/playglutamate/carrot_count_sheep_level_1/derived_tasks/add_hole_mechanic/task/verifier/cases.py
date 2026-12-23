"""What the submitted game is asked to do, with expected answers from the reference game."""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

from carrot_count_sheep.env import CarrotCountSheepEnv
from jail import JAIL, level_file

from interfaces.environment import Action
from interfaces.serialization import JsonObject, JsonValue

SEED = 20_261
MOVES = ("up", "down", "left", "right")
LETTERS = {"U": "up", "D": "down", "L": "left", "R": "right"}


@dataclass(frozen=True, slots=True)
class Case:
    ask: JsonObject
    expected: JsonValue


@dataclass(frozen=True, slots=True)
class Example:
    """Written by hand, so a mistake in the reference can't hide."""

    check: str
    level: str
    moves: str
    players: tuple[tuple[int, int], ...]
    sheep: tuple[tuple[int, int, int], ...] = ()
    holes: tuple[tuple[int, int, int], ...] = ()
    status: str = "playing"


EXAMPLES = (
    Example("hole_blocks_carrot", "@.h3..", "R", ((0, 0),), holes=((1, 0, 3),)),
    Example("hole_blocks_carrot", "..h1@.\n......", "LDLLU", ((0, 0),), holes=((1, 0, 1),)),
    Example("smaller_sheep", "@.s2h5..", "R", ((1, 0),), holes=((2, 0, 3),)),
    Example("smaller_sheep", "@.s2h5..", "RR", ((1, 0),), holes=((2, 0, 3),)),
    Example("smaller_sheep", "@.\ns1\nh9\n..", "D", ((0, 1),), holes=((0, 2, 8),)),
    Example("equal_sheep", "@.s3h3....", "R", ((1, 0),)),
    Example("equal_sheep", "@.s3h3....", "RRR", ((3, 0),)),
    Example("equal_sheep", "..h2s2@.##", "LLL", ((0, 0),)),
    Example("bigger_sheep", "@.s5h2....", "R", ((1, 0),), sheep=((2, 0, 3),)),
    Example("bigger_sheep", "@.s5h2....", "RR", ((2, 0),), sheep=((3, 0, 3),)),
    Example("bigger_sheep", "@.s5h1h1..", "R", ((1, 0),), sheep=((2, 0, 4),), holes=((3, 0, 1),)),
    Example("bigger_sheep", "@.s5h1h1..", "RR", ((2, 0),), sheep=((3, 0, 3),)),
    Example("bigger_sheep", "@.s5h2P.", "RR", ((2, 0),)),
    Example("lines_of_sheep", "@.s1s2h3..", "R", ((1, 0),), sheep=((2, 0, 1),), holes=((3, 0, 1),)),
    Example("lines_of_sheep", "@.s1s2h3..", "RR", ((2, 0),)),
    Example("lines_of_sheep", "@.s4s1s1h1..", "R", ((1, 0),), sheep=((2, 0, 4), (3, 0, 1))),
    Example("lines_of_sheep", "@.s1s2s3h9", "R", ((1, 0),), sheep=((2, 0, 1), (3, 0, 2)), holes=((4, 0, 6),)),
    Example("lines_of_sheep", "@.s1s2s3h9", "RRR", ((3, 0),), holes=((4, 0, 3),)),
    Example("lines_of_sheep", "@.s1s4h2##", "R", ((1, 0),), sheep=((2, 0, 1), (3, 0, 2))),
    Example("lines_of_sheep", "@.s1s4h2##", "RR", ((2, 0),), sheep=((3, 0, 3),)),
)


def played(env: CarrotCountSheepEnv, actions: list[tuple[str, int]]) -> JsonValue:
    """The reference's answer, in the shape `play_cases.py` gives it."""
    first = env.state()
    steps = []
    for name, player in actions:
        result = env.step(Action(name, player))
        steps.append([env.view(), result.changed, result.status.value])
    return [first, steps, env.state()]


def play(text: str, actions: list[tuple[str, int]]) -> Case:
    level = level_file(text)
    env = CarrotCountSheepEnv(Path(f"{JAIL}{level}"))
    return Case({"op": "play", "level": level, "actions": actions}, played(env, actions))


def example_cases() -> list[tuple[str, Case]]:
    found = []
    for example in EXAMPLES:
        case = play(example.level + "\n", [(LETTERS[m], 0) for m in example.moves])
        state = case.expected[1][-1][0]
        by_hand = [example.players, example.sheep, example.holes, example.status]
        reference = [
            tuple(map(tuple, state["players"])),
            tuple(map(tuple, state["sheep"])),
            tuple(map(tuple, state["holes"])),
            state["status"],
        ]
        if by_hand != reference:
            raise AssertionError(f"the reference disagrees with {example}")
        found.append((example.check, case))
    return found


def code_cases() -> list[Case]:
    cases = [play(f"@.h{value}..\n", []) for value in range(1, 10)]
    bad = ("h0", "h.", "hh", "ha", "h#", "H3")
    return cases + [Case({"op": "parse", "level": level_file(f"@.{c}..\n")}, "ValueError") for c in bad]


def random_level(rng: random.Random) -> str:
    width, height = rng.randint(5, 8), rng.randint(4, 6)
    cells = ["##"] * rng.randint(0, 3) + ["~~"] * rng.randint(0, 2) + ["P."] * rng.randint(0, 2)
    cells += [f"h{rng.randint(1, 6)}" for _ in range(rng.randint(2, 5))]
    cells += [f"s{rng.randint(1, 6)}" for _ in range(rng.randint(3, 6))]
    cells += ["@."] * rng.choice((1, 1, 1, 2))
    cells = cells[-width * height :]
    cells += [".."] * (width * height - len(cells))
    rng.shuffle(cells)
    rows = [cells[y * width : (y + 1) * width] for y in range(height)]
    if rng.random() < 0.6:
        rows[rng.randrange(height)] = _line_into_hole(rng, width)
    if rng.random() < 0.5:
        rows = [row[::-1] for row in rows]
    if rng.random() < 0.5:
        rows = [list(column) for column in zip(*rows, strict=True)]
    return "\n".join("".join(row) for row in rows) + "\n"


def _line_into_hole(rng: random.Random, width: int) -> list[str]:
    """A row where a carrot is about to push a line of sheep into a hole. Chance alone rarely makes one."""
    sheep = [f"s{rng.randint(1, 6)}" for _ in range(rng.randint(1, width - 2))]
    row = ["@.", *sheep, f"h{rng.randint(1, 9)}"]
    return row + [".."] * (width - len(row))


def random_actions(rng: random.Random, level: str, count: int, *, undo: bool) -> list[tuple[str, int]]:
    """Mostly random moves that change the board without losing, with a taste for pushing into holes."""
    env = CarrotCountSheepEnv(Path(f"{JAIL}{level_file(level)}"))
    players = level.count("@")
    actions = []
    for _ in range(count):
        before, player = env.state(), rng.randrange(players)
        choices = {"any": list(MOVES), "changes": [], "sheep": [], "holes": []}
        for name in MOVES:
            result = env.step(Action(name, player))
            if result.changed and result.status != "lost":
                choices["changes"].append(name)
                for part in ("sheep", "holes"):
                    if result.state[part] != before[part]:
                        choices[part].append(name)
            env.load_state(before)
        wanted = rng.choices(("holes", "sheep", "changes", "any"), (5, 3, 4, 1))[0]
        name = rng.choice(choices[wanted] or choices["changes"] or choices["any"])
        if undo and rng.random() < 0.25:
            name = rng.choice(("undo", "undo", "undo", "undo", "restart"))
        env.step(Action(name, player))
        actions.append((name, player))
    return actions


def random_cases(boards: int, moves: int, *, undo: bool) -> list[Case]:
    rng = random.Random(f"{SEED}-{undo}")
    levels = [random_level(rng) for _ in range(boards)]
    return [play(level, random_actions(rng, level, moves, undo=undo)) for level in levels]


def load_cases() -> list[Case]:
    """Resume a game half way through on a fresh environment, including states saved before holes existed."""
    rng = random.Random(f"{SEED}-load")
    cases = []
    for number in range(40):
        level = random_level(rng)
        old = number % 4 == 0
        if old:
            level = "".join(".." if c.startswith("h") else c for c in _codes(level))
        actions = random_actions(rng, level, 24, undo=True)
        path = level_file(level)
        env = CarrotCountSheepEnv(Path(f"{JAIL}{path}"))
        for name, player in actions[:12]:
            env.step(Action(name, player))
        state = env.state()
        if old:
            boards = [state, *state["undo"]]
            for board in boards:
                del board["holes"]
        resumed = CarrotCountSheepEnv(Path(f"{JAIL}{path}"))
        resumed.load_state(state)
        rest = actions[12:]
        ask = {"op": "play", "level": path, "state": state, "actions": rest}
        cases.append(Case(ask, played(resumed, rest)))
    return cases


def _codes(level: str) -> list[str]:
    return [c for row in level.splitlines() for c in (*(row[i : i + 2] for i in range(0, len(row), 2)), "\n")]


def level_1_cases() -> list[Case]:
    """The default level, which must play as it always did."""
    rng = random.Random(f"{SEED}-level-1")
    solution = [(LETTERS[m], 0) for m in "URURRRULULDDLULLDRRURDD"]
    games = [solution] + [
        [(rng.choice((*MOVES, *MOVES, "undo", "restart")), 0) for _ in range(60)] for _ in range(20)
    ]
    return [Case({"op": "play", "actions": a}, played(CarrotCountSheepEnv(), a)) for a in games]
