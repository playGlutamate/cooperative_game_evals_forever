"""Simpler learners to compare the solution with: `uv run python <path to this file>`.

They go through the grader's own code, with the same budget, against worms 100000 to 100399. Those are
neither the hidden ones nor any that the solution has studied or been chosen by.
"""

from __future__ import annotations

import random
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(REPOSITORY), str(HERE.parents[1] / "environment"), str(HERE)]
sys.path[:0] = [str(HERE / "task" / part) for part in ("shared", "verifier", "solution/learner")]

import worm_verify  # noqa: E402
from learner import TACTICS, WORMS, Learner  # noqa: E402
from strange import Tactics  # noqa: E402
from study import sensible  # noqa: E402

SEEDS = range(100_000, 100_400)


def blind(rng: random.Random) -> Tactics:
    distances = (float(rng.randint(0, 7)) for _ in range(3))
    return Tactics(*distances, *(float(rng.randint(0, 1)) for _ in range(3)))


class Fixed:
    """The one set that did best against the studied worms, and no practice."""

    def act(self, asked: dict) -> dict:
        return {"choose": TACTICS[max(range(len(TACTICS)), key=lambda i: sum(worm[i][0] for worm in WORMS))]}


class TrialAndError:
    """Tries new tactics until some win, then repeats or varies the best. It has never studied a worm."""

    new = staticmethod(sensible)

    def __init__(self) -> None:
        self.rng, self.scores = random.Random(0), {}

    def mean(self, tactics: Tactics) -> float:
        scores = self.scores[tactics]
        return (sum(scores) + 0.15) / (len(scores) + 1)

    def act(self, asked: dict) -> dict:
        last = asked["last"]
        if last and not last["broken_off"]:
            # Among defeats, a long one is a little better. Among wins, a short one is.
            score = 1.1 - last["steps"] / 4000 if last["won"] else last["steps"] / 4000
            self.scores.setdefault(Tactics.read(last["tactics"]), []).append(score)
        best = max(self.scores, key=self.mean, default=None)
        if asked["steps_left"] == 0:
            return {"choose": (best or self.new(self.rng)).to_json()}
        if best is None or self.mean(best) < 0.45 or self.rng.random() < 0.2:
            return {"practise": self.new(self.rng).to_json()}
        return {"practise": best.to_json()}


class Blind(TrialAndError):
    new = staticmethod(blind)


class Repeats(Learner):
    """The solution, but it practises with the same tactics every time."""

    def next_test(self, chances: list[float]) -> int:
        return max(range(len(TACTICS)), key=lambda i: sum(worm[i][0] for worm in WORMS))


class AtRandom(Learner):
    """The solution, but it practises with any tactics."""

    def __init__(self) -> None:
        super().__init__()
        self.rng = random.Random(0)

    def next_test(self, chances: list[float]) -> int:
        return self.rng.randrange(len(TACTICS))


class InTurn(Learner):
    """The solution, but it goes through the tactics one after the other."""

    def __init__(self) -> None:
        super().__init__()
        self.order = random.Random(0).sample(range(len(TACTICS)), len(TACTICS)) * 4

    def next_test(self, chances: list[float]) -> int:
        return self.order.pop()


LEARNERS = {
    "fixed numbers, no practice": Fixed,
    "blind trial and error": Blind,
    "sensible trial and error": TrialAndError,
    "studied, always the same test": Repeats,
    "studied, tests at random": AtRandom,
    "studied, tests in turn": InTurn,
    "studied, picks each test (the solution)": Learner,
}


def share_won(job: tuple[str, int]) -> float:
    name, seed = job

    class Player:
        """Stands in for the jail, in this process."""

        def __init__(self, seconds: float) -> None:
            self.learner = LEARNERS[name]()

        def __enter__(self) -> Player:
            return self

        def __exit__(self, *error: object) -> None:
            pass

        def ask(self, asked: dict) -> dict:
            return self.learner.act(asked)

    worm_verify.Player = Player
    return worm_verify.teach(seed).won / worm_verify.TESTS


def main() -> None:
    with Pool() as pool:
        for name in LEARNERS:
            shares = pool.map(share_won, [(name, seed) for seed in SEEDS], chunksize=4)
            error = statistics.stdev(shares) / len(shares) ** 0.5
            print(f"{name:40} {statistics.fmean(shares):.3f} +- {error:.3f}", flush=True)


if __name__ == "__main__":
    main()
