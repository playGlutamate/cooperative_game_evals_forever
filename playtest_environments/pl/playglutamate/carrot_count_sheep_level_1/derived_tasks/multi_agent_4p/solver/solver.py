"""Finds the fewest total moves that win the four carrot level, and proves nothing shorter exists.

Breadth first over the real game engine, with players taking turns in a fixed order. Every position reachable
in N moves is visited, except positions that cannot win any more (see `moves_still_needed`), so the first win
found is a shortest one. The README has the commands.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from dataclasses import replace
from itertools import combinations, product

from carrot_count_sheep.engine import DIRECTIONS, FLOOR, PEN, Board, Position, move
from coop_rules import load_start

LIMIT = 24

type Key = tuple[tuple[Position, ...], tuple[tuple[Position, int], ...]]
type Layer = dict[Key, tuple[Board, Key | None, str]]


def key(board: Board) -> Key:
    return board.players, tuple(sorted(board.sheep.items()))


def moves_still_needed(board: Board, pen: Position) -> int | None:
    """A lower bound on moves to a win, or None when the board can no longer be won.

    Sheep never separate, so after a merge there are too few left for the countdown. Otherwise a sheep needs a
    move per tile to the pen, then each lower numbered sheep needs a penning move of its own, then a carrot
    walks in.
    """
    if board.lost or len(board.sheep) != board.next_needed:
        return None
    return 1 + max(
        (abs(x - pen[0]) + abs(y - pen[1]) + value - 1 for (x, y), value in board.sheep.items()), default=0
    )


def shortest_win(start: Board, budget: int, workers: frozenset[int] | None = None) -> list[str] | None:
    """Directions of a shortest win within `budget` total moves, or None if there is none.

    With `workers`, only those players may push sheep or enter the pen. The others may still walk anywhere,
    and may also stay put for free, which is more than the real rules allow them.
    """
    pen = next((x, y) for y, row in enumerate(start.grid) for x, cell in enumerate(row) if cell == PEN)
    layers: list[Layer] = [{key(start): (start, None, "")}]
    for turn in range(budget):
        player = turn % len(start.players)
        idle = workers is not None and player not in workers
        following: Layer = {}
        for parent, (board, _, _) in layers[-1].items():
            if idle:
                following.setdefault(parent, (board, parent, "stay"))
            for direction in DIRECTIONS:
                after = move(board, direction, player)
                if idle and (after.won or after.sheep != board.sheep):
                    continue
                if after.won:
                    return [*_path(layers, parent), direction]
                needed = moves_still_needed(after, pen)
                if needed is not None and turn + 1 + needed <= budget:
                    following.setdefault(key(after), (after, parent, direction))
        layers.append(following)
    return None


def _path(layers: list[Layer], last: Key) -> list[str]:
    path: list[str] = []
    at: Key | None = last
    for layer in reversed(layers):
        assert at is not None
        _, at, direction = layer[at]
        path.append(direction)
    return path[-2::-1]


def optimum(start: Board, limit: int = LIMIT) -> list[str] | None:
    """Raising the budget one move at a time keeps the search small and changes nothing about the answer."""
    return next((path for budget in range(1, limit + 1) if (path := shortest_win(start, budget))), None)


def seatings(level: Board) -> Iterator[Board]:
    """Player 1 stays on the original start. The rest get one quarter of the board each, counter-clockwise."""
    corners = [((4, 7), (4, 6)), ((4, 7), (1, 4)), ((1, 4), (1, 4))]
    free = [
        [
            (x, y)
            for x, y in product(range(*xs), range(*ys))
            if level.terrain((x, y)) == FLOOR and (x, y) not in level.sheep
        ]
        for xs, ys in corners
    ]
    for others in product(*free):
        yield replace(level, players=(level.players[0], *others))


def report(start: Board) -> None:
    path = optimum(start)
    if path is None:
        print(f"{start.players}: no win within {LIMIT}")
        return
    needed = [
        n
        for n in range(1, 5)
        if any(shortest_win(start, len(path), frozenset(team)) for team in combinations(range(4), n))
    ]
    print(f"{start.players}: optimum {len(path)}, carrots that must do useful work: {min(needed)}")
    print("  " + " ".join(path), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", action="store_true", help="report every seating")
    args = parser.parse_args()
    level = load_start()
    for start in seatings(level) if args.search else [level]:
        report(start)


if __name__ == "__main__":
    main()
