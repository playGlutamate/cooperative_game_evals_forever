"""Trains two bots in one world, every strategy on the same budget: `python <path to this file> agreeing`.

Only the fight is tuned: how to move while holding and while striking, and three more numbers. The
seeds are not those of the bot that plays alone. Training, curve and test never overlap.
"""

from __future__ import annotations

import argparse
import json
import pickle
import random
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bot import Bot  # noqa: E402
from pair import FIGHT, STRATEGIES, pair, untrained  # noqa: E402
from train import MAX_STEPS, Game, Numbers, Search, boss_damage  # noqa: E402

TRAINING_SEEDS = range(10_000, 11_000)
CURVE_SEEDS = range(12_000, 12_040)
TEST_SEEDS = range(13_000, 13_200)
OPENINGS, CROWD, KEEP, FIGHTS, ROUNDS = 160, 48, 10, 12, 12
FIGHT_STEPS = 900


def play(game: Game, bots: list[Bot], limit: int, *, until: str = "") -> None:
    """One step is an action of both. Each decides before it sees what the other has just done."""
    while game.status == "playing" and game.step_count < limit:
        if (until == "wake" and game.boss) or until in game.latched:
            return
        actions = [bot.act(game.observe(number)) for number, bot in enumerate(bots)]
        for number, action in enumerate(actions):
            try:
                game.step(action["name"], action.get("args"), number)
            except ValueError:
                game.step("wait", {}, number)


def opening(job: tuple[str, int]) -> bytes | None:
    strategy, seed = job
    game, bots = Game(seed, 2), pair(strategy, untrained())
    play(game, bots, 5000, until="wake")
    return pickle.dumps((game.to_json(), bots)) if game.boss else None


def fight(job: tuple[Numbers, bytes]) -> float:
    numbers, saved = job
    state, bots = pickle.loads(saved)
    game = Game.from_json(state)
    for bot in bots:
        bot.p.update(numbers)
    play(game, bots, game.step_count + FIGHT_STEPS, until="boss_down")
    alive = game.status == "playing"
    return boss_damage(game) + ("boss_down" in game.latched) + 0.2 * alive


def whole_game(job: tuple[str, Numbers | None, int]) -> tuple[bool, int, int]:
    strategy, numbers, seed = job
    game = Game(seed, 2)
    play(game, pair(strategy, numbers), MAX_STEPS)
    return game.status == "won", len(game.milestones), game.step_count


def measure(pool: Pool, strategy: str, numbers: Numbers | None, seeds: range) -> dict[str, float]:
    results = pool.map(whole_game, [(strategy, numbers, seed) for seed in seeds], chunksize=1)
    return {
        "games": len(results),
        "wins": sum(won for won, _, _ in results),
        "mean_milestones": round(statistics.fmean(r[1] for r in results), 3),
    }


def train(strategy: str) -> None:
    rng = random.Random(0)
    folder = HERE / "training" / "pair"
    folder.mkdir(parents=True, exist_ok=True)
    numbers = untrained()
    spread = {f"{role}.{n}": 0.7 for role in ("hold", "strike") for n in FIGHT}
    search = Search({n: numbers[n] for n in spread}, spread, rng)
    with Pool() as pool:
        rows = [{"round": 0, **measure(pool, strategy, numbers, CURVE_SEEDS)}]
        print(strategy, rows[-1], flush=True)
        jobs = [(strategy, seed) for seed in TRAINING_SEEDS[:OPENINGS]]
        saved = [s for s in pool.map(opening, jobs, chunksize=2) if s]
        for number in range(1, ROUNDS + 1):
            chosen = rng.sample(saved, FIGHTS)
            tried = search.ask(CROWD)
            scores = pool.map(fight, [(t, c) for t in tried for c in chosen], chunksize=4)
            means = [statistics.fmean(scores[i * FIGHTS :][:FIGHTS]) for i in range(CROWD)]
            search.tell(tried, means, KEEP)
            numbers |= search.centre
            print(strategy, number, f"best {max(means):.2f} mean {statistics.fmean(means):.2f}", flush=True)
            if number % 3:
                continue
            row = {"round": number, **measure(pool, strategy, numbers, CURVE_SEEDS)}
            if (row["wins"], row["mean_milestones"]) >= max((r["wins"], r["mean_milestones"]) for r in rows):
                (folder / f"{strategy}.json").write_text(
                    json.dumps(numbers, indent=1) + "\n", encoding="utf-8"
                )
            rows.append(row)
            curve = {"curve_seeds": [CURVE_SEEDS[0], CURVE_SEEDS[-1]], "rows": rows}
            (folder / f"{strategy}_curve.json").write_text(
                json.dumps(curve, indent=1) + "\n", encoding="utf-8"
            )
            print(strategy, row, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strategy", choices=list(STRATEGIES))
    train(parser.parse_args().strategy)


if __name__ == "__main__":
    main()
