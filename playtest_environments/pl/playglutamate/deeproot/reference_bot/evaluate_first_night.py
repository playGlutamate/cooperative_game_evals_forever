"""Does the partner bring a beginner through the first night? `python <path to this file> --games 100`.

The beginners are scripts that only walk: they never craft, dig or fight. They are no measure of real people.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, deque
from functools import partial
from multiprocessing import Pool
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bot import OPEN, Act, Observation  # noqa: E402
from partner import Partner  # noqa: E402
from shelter import CALLS  # noqa: E402
from train import Game  # noqa: E402

SEEDS = range(24300, 24400)  # not used while writing the shelter
DUSK = 0.75
LIMIT = 1200  # steps, long after the first dawn
BEGINNERS = {
    "follows": "stands still, and walks to the bot when it calls",
    "late": "the same, but sets out only after dusk",
    "ignores": "stands still, whatever the bot says",
    "near": "walks after the bot all day",
}
WAYS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
WAIT: Act = {"name": "wait"}


class Beginner:
    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.called = self.dark = False

    def act(self, o: Observation) -> Act:
        partner = o["partners"][0]
        self.called = self.called or partner["said"] == CALLS
        self.dark = self.dark or o["day"] >= DUSK
        sets_out = {"follows": self.called, "late": self.called and self.dark, "near": True}
        if not sets_out.get(self.kind, False):
            return WAIT
        return walk(o, tuple(partner["pos"]), 1 if self.called else 3)


def walk(o: Observation, to: tuple[int, ...], close: int) -> Act:
    """One step on foot along a way that is in sight, without digging or building."""
    view, start = o["blocks"], tuple(o["pos"])
    (x0, y0, z0), (wide, high, deep) = view["origin"], view["size"]
    cells = view["cells"].encode()

    def is_open(x: int, y: int, z: int) -> bool:
        x, y, z = x - x0, y - y0, z - z0
        return 0 <= x < wide and 0 <= y < high and 0 <= z < deep and cells[(y * deep + z) * wide + x] in OPEN

    def left(c: tuple[int, ...]) -> int:
        return sum(abs(a - b) for a, b in zip(c, to, strict=True))

    came: dict[tuple[int, ...], tuple[tuple[int, ...], str]] = {start: (start, "")}
    queue, best = deque([start]), start
    while queue and left(best) > close:
        here = queue.popleft()
        x, y, z = here
        for name, (dx, dz) in WAYS.items():
            nx, ny, nz = x + dx, y, z + dz
            if not is_open(nx, ny, nz):
                ny += 1
                if not is_open(x, y + 2, z):
                    continue
            if not (is_open(nx, ny, nz) and is_open(nx, ny + 1, nz)):
                continue
            fall = 0
            while fall < 4 and is_open(nx, ny - 1, nz):
                ny, fall = ny - 1, fall + 1
            to_there = (nx, ny, nz)
            if fall < 4 and to_there not in came:
                came[to_there] = (here, name)
                queue.append(to_there)
                best = min(best, to_there, key=left)
    if best == start:
        return WAIT
    while came[best][0] != start:
        best = came[best][0]
    return {"name": "move", "args": {"dir": came[best][1]}}


def play(kind: str, seed: int) -> dict[str, Any]:
    game, partner, person = Game(seed, 2), Partner(), Beginner(kind)
    while game.status == "playing" and "first_night" not in game.milestones and game.step_count < LIMIT:
        for number, player in enumerate((person, partner)):
            act = player.act(game.observe(number))
            game.step(act["name"], act.get("args"), number)
    death = next((e for e in game.events if e["kind"] == "death"), {})
    return {
        "lived": "first_night" in game.milestones,
        "hurt": game.players[0].health < 20,
        "where": partner.shelter.phase or "nowhere",
        "end": f"{'partner' if death.get('player') else 'person'} to {death.get('by')}",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--first", type=int, default=SEEDS[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    seeds = range(args.first, args.first + args.games)
    results: dict[str, Any] = {"seeds": [seeds[0], seeds[-1]], "games": len(seeds), "beginners": {}}
    with Pool() as pool:
        for kind in BEGINNERS:
            played = pool.map(partial(play, kind), seeds, chunksize=1)
            row = results["beginners"][kind] = {
                "lived": sum(p["lived"] for p in played),
                "unhurt": sum(p["lived"] and not p["hurt"] for p in played),
                "shelter_at_the_end": dict(sorted(Counter(p["where"] for p in played).items())),
                "ends": dict(sorted(Counter(p["end"] for p in played if not p["lived"]).items())),
            }
            print(kind, json.dumps(row), flush=True)
    if args.out:
        args.out.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
