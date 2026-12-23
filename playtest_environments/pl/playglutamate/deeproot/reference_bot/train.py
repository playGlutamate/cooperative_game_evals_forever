"""Trains the reference bot with the cross-entropy method: try many variations, keep the best, narrow down.

    uv run python <path to this file>            # about @M@ minutes on four cores
    uv run python <path to this file> --quick    # a small run in a temporary folder, to see that it works

Stage 1 tunes how the bot moves in the fight, on games saved at the moment the worm wakes. Stage 2 tunes every
number on whole games. The seeds for training, for the curve and for the final test never overlap.
"""

from __future__ import annotations

import argparse
import json
import pickle
import random
import statistics
import sys
import tempfile
import time
from collections.abc import Sequence
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

from bot import DEFAULTS, Bot  # noqa: E402
from deeproot.engine import KINDS, MAX_STEPS, Game  # noqa: E402

TRAINING_SEEDS = range(1000, 2000)
CURVE_SEEDS = range(2000, 2060)
TEST_SEEDS = range(3000, 3200)
FIGHT_STEPS = 700
BOSS_HEALTH = KINDS["gnaw"].health

# The numbers of the plan, each with the lowest and the highest value worth trying.
RANGES: dict[str, tuple[float, float]] = {
    "logs": (5, 14),
    "stone": (14, 60),
    "eat_at": (6, 18),
    "hunt_at": (3, 13),
    "larder": (0, 8),
    "hide_at": (0, 14),
    "leave_at": (8, 20),
    "fight_range": (1, 10),
    "mine_depth": (17, 23),
    "torch_every": (5, 60),
    "boss_health": (8, 20),
    "unknown_cost": (1, 10),
    "greed": (1, 4),
    "dig_weight": (0.4, 2.5),
}
FIGHT = [name for name in DEFAULTS if "." in name]

type Numbers = dict[str, float]


def play_on(game: Game, bot: Bot, limit: int) -> None:
    while game.status == "playing" and game.step_count < limit:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))


def boss_damage(game: Game) -> float:
    if "boss_down" in game.latched:
        return 1.0
    head = next((m for m in game.mobs if m.kind == "gnaw"), None)
    return 0.0 if head is None else 1 - head.health / BOSS_HEALTH


def opening(seed: int) -> bytes | None:
    """A game and the bot's memory of it, saved when the worm wakes. None if the bot does not get that far."""
    game, bot = Game(seed), Bot({})
    while game.status == "playing" and game.step_count < 5000:
        if game.boss:
            return pickle.dumps((game.to_json(), bot))
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    return None


def fight(job: tuple[Numbers, bytes]) -> float:
    numbers, saved = job
    state, bot = pickle.loads(saved)
    game = Game.from_json(state)
    bot.p.update(numbers)
    limit = game.step_count + FIGHT_STEPS
    while game.status == "playing" and game.step_count < limit and "boss_down" not in game.latched:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    done = "boss_down" in game.latched
    return boss_damage(game) + done * (1 + 0.5 * game.players[0].health / 20)


def whole_game(job: tuple[Numbers, int]) -> tuple[float, bool, int, int]:
    """Fitness, won, milestones, steps."""
    numbers, seed = job
    game, bot = Game(seed), Bot(numbers)
    play_on(game, bot, MAX_STEPS)
    won, reached = game.status == "won", len(game.milestones)
    galls = (4 - game.galls_left) / 4
    fitness = reached + galls + boss_damage(game) + 2 * won - game.step_count / MAX_STEPS
    return fitness, won, reached, game.step_count


class Search:
    """One bell curve for each number. Every round moves the curves towards the best of what they produced."""

    def __init__(self, start: Numbers, spread: Numbers, rng: random.Random) -> None:
        self.centre, self.spread, self.rng = dict(start), dict(spread), rng
        self._least = {name: s * 0.15 for name, s in spread.items()}

    def ask(self, count: int) -> list[Numbers]:
        found = [dict(self.centre)]  # the centre itself always competes
        for _ in range(count - 1):
            new = {n: self._fit(n, self.rng.gauss(self.centre[n], self.spread[n])) for n in self.spread}
            found.append(new)
        return found

    @staticmethod
    def _fit(name: str, value: float) -> float:
        low, high = RANGES.get(name, (-5.0, 5.0))
        return round(min(high, max(low, value)), 4)

    def tell(self, tried: Sequence[Numbers], scores: Sequence[float], keep: int) -> None:
        order = sorted(range(len(tried)), key=lambda i: -scores[i])[:keep]
        for name in self.spread:
            values = [tried[i][name] for i in order]
            self.centre[name] = round(0.3 * self.centre[name] + 0.7 * statistics.fmean(values), 4)
            self.spread[name] = max(
                self._least[name], 0.3 * self.spread[name] + 0.7 * statistics.pstdev(values)
            )


class Log:
    def __init__(self, folder: Path, seeds: Sequence[int]) -> None:
        self.folder, self.seeds, self.rows, self.start = folder, seeds, [], time.perf_counter()
        (folder / "checkpoints").mkdir(parents=True, exist_ok=True)

    def checkpoint(self, pool: Pool, number: int, stage: str, numbers: Numbers) -> None:
        """Saves the numbers and measures them on whole games that training never sees."""
        results = pool.map(whole_game, [(numbers, seed) for seed in self.seeds], chunksize=2)
        wins = [steps for _, won, _, steps in results if won]
        row = {
            "checkpoint": number,
            "stage": stage,
            "minutes": round((time.perf_counter() - self.start) / 60, 1),
            "games": len(results),
            "wins": len(wins),
            "mean_milestones": round(statistics.fmean(r[2] for r in results), 3),
            "median_steps_of_wins": statistics.median(wins) if wins else None,
        }
        self.rows.append(row)
        path = self.folder / "checkpoints" / f"{number:03}.json"
        path.write_text(json.dumps(numbers, indent=1) + "\n", encoding="utf-8")
        curve = {
            "method": "cross-entropy method",
            "curve_seeds": [self.seeds[0], self.seeds[-1]],
            "rows": self.rows,
        }
        (self.folder / "curve.json").write_text(json.dumps(curve, indent=1) + "\n", encoding="utf-8")
        print(row, flush=True)


def train(folder: Path, *, quick: bool) -> None:
    rng = random.Random(0)
    crowd, keep = (8, 3) if quick else (64, 12)
    crowd_2 = 8 if quick else 40
    fights, games = (4, 2) if quick else (16, 10)
    rounds_1, rounds_2 = (2, 1) if quick else (12, 10)
    log = Log(folder, CURVE_SEEDS[:4] if quick else CURVE_SEEDS)
    numbers = dict(DEFAULTS)
    with Pool() as pool:
        log.checkpoint(pool, 0, "start", numbers)
        wanted = TRAINING_SEEDS[:12] if quick else TRAINING_SEEDS[:240]
        saved = [s for s in pool.map(opening, wanted, chunksize=2) if s]
        print(f"{len(saved)} fights saved from {len(wanted)} games", flush=True)
        search = Search({n: numbers[n] for n in FIGHT}, dict.fromkeys(FIGHT, 1.0), rng)
        for number in range(1, rounds_1 + 1):
            chosen = rng.sample(saved, min(fights, len(saved)))
            tried = search.ask(crowd)
            scores = pool.map(fight, [(t, c) for t in tried for c in chosen], chunksize=8)
            means = [statistics.fmean(scores[i * len(chosen) :][: len(chosen)]) for i in range(len(tried))]
            search.tell(tried, means, keep)
            numbers.update(search.centre)
            print(f"round {number}: best {max(means):.2f}, mean {statistics.fmean(means):.2f}", flush=True)
            log.checkpoint(pool, number, "fight", numbers)
        spread = {n: (high - low) / 6 for n, (low, high) in RANGES.items()} | dict.fromkeys(FIGHT, 0.2)
        search = Search(numbers, spread, rng)
        for number in range(rounds_1 + 1, rounds_1 + rounds_2 + 1):
            seeds = rng.sample(TRAINING_SEEDS, games)
            tried = search.ask(crowd_2)
            results = pool.map(whole_game, [(t, s) for t in tried for s in seeds], chunksize=4)
            means = [statistics.fmean(r[0] for r in results[i * games :][:games]) for i in range(crowd_2)]
            search.tell(tried, means, max(3, crowd_2 // 5))
            numbers = dict(search.centre)
            print(f"round {number}: best {max(means):.2f}, mean {statistics.fmean(means):.2f}", flush=True)
            log.checkpoint(pool, number, "whole game", numbers)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--out", type=Path, default=HERE / "training")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="deeproot-")) if args.quick else args.out
    train(folder, quick=args.quick)
    print(f"wrote {folder}")


if __name__ == "__main__":
    main()
