"""Trains a walker for Wickerwood from nothing, in rounds, and writes down what the page shows.

    uv run python -m core.cli train wickerwood

`wood_learner.py` is the walker. In each round it walks through new woods, trying things out, and then fits
its weights to how far those walks got. A seed gives the same walker on every machine, only sooner or later.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import multiprocessing
import os
import shlex
import signal
import sys
import threading
import time
from collections import Counter
from collections.abc import Iterator
from multiprocessing.pool import Pool
from pathlib import Path
from statistics import fmean
from typing import Any

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "core" / "cli.py").is_file())
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from wood_learner import FLOORS, FOES, OFFERED, Lessons, Mind, Walked, fitted, walk  # noqa: E402

type Json = dict[str, Any]

SCHEMA = "wickerwood-training/1"
ROUNDS, WALKS, TOGETHER = 24, 600, 20
KEEP = (0.7, 0.93)  # how much of the older rounds still counts, in the first ten rounds and later
DARE = (1.0, 0.3)  # how much it tries out, in the same way
# Seeds that no training here uses. The numbers of the bot that we ship were trained on others, too.
TESTS = range(5_000_000, 5_001_000)
# What the bot that we ship wins of these, by ../derived_tasks/build_the_walker/training/evaluate.py.
SHIPPED = 820


def wood_of(seed: int, number: int, place: int) -> int:
    """The seed of a walk. Every wood is walked through once."""
    return (seed + 1) * 100_000_000 + number * 10_000 + place


def replace(path: Path, text: str) -> None:
    """The old file or the new one, never a half of it."""
    other = path.with_suffix(".new")
    other.write_text(text, encoding="utf-8")
    os.replace(other, path)


class Training:
    """What is known after the last finished round. A round that was cut off is walked again."""

    def __init__(self, folder: Path, seed: int, *, quick: bool) -> None:
        self.folder, self.lines, self.mind, self.lessons = folder, list[Json](), Mind(), Lessons()
        self.state: Json = {"schema": SCHEMA, "seed": seed, "quick": quick, "seconds": 0.0, "lines": 0}
        (folder / "minds").mkdir(parents=True, exist_ok=True)
        if (folder / "state.json").is_file():
            self.state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
            if self.state["schema"] != SCHEMA:
                raise SystemExit(f"{folder} holds another kind of training. Add --new to start again.")
            text = (folder / "rounds.jsonl").read_text(encoding="utf-8")
            self.lines = [json.loads(line) for line in text.splitlines()[: self.state["lines"]]]
            self.lessons = Lessons(**self.state.pop("lessons"))
            self.mind = mind_of(folder, len(self.done))

    @property
    def done(self) -> list[Json]:
        return [line for line in self.lines if line["kind"] == "round"]

    def tell(self, rounds: int) -> None:
        """The first line says how many rounds are planned. That changes when somebody trains further."""
        walks = TOGETHER if self.state["quick"] else WALKS
        start = {"kind": "start", "schema": SCHEMA, "seed": self.state["seed"], "rounds": rounds}
        self.lines[:1] = [start | {"walks": walks, "cores": os.cpu_count()}]
        replace(self.folder / "rounds.jsonl", "".join(json.dumps(line) + "\n" for line in self.lines))

    def add(self, line: Json) -> None:
        self.lines.append(line)
        with (self.folder / "rounds.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(line, separators=(",", ":")) + "\n")

    def keep_mind(self) -> None:
        """With what it will walk the next round. The page needs it to show a walk again."""
        path = self.folder / "minds" / f"{len(self.done)}.json"
        replace(path, json.dumps(self.mind.to_json()) + "\n")
        self.mind = mind_of(self.folder, len(self.done))  # as rounded, so that a pause changes nothing

    def save(self, line: Json) -> None:
        """The line is written before the state, which says how many lines count."""
        self.add(line)
        if line["kind"] == "round":
            self.keep_mind()
        self.state |= {"seconds": line["seconds"], "lines": len(self.lines)}
        told = self.state | {"lessons": self.lessons.to_json()}
        replace(self.folder / "state.json", json.dumps(told) + "\n")


def mind_of(folder: Path, rounds: int) -> Mind:
    """What it had learned after so many rounds."""
    return Mind(**json.loads((folder / "minds" / f"{rounds}.json").read_text(encoding="utf-8")))


# --- in the other processes ---


def some_walks(job: tuple[list[int], Mind]) -> tuple[Lessons, list[Walked]]:
    woods, mind = job
    lessons = Lessons()
    return lessons, [walk(wood, mind, lessons) for wood in woods]


def one_test(job: tuple[int, Mind]) -> tuple[bool, int]:
    done = walk(*job)
    return done.won, done.floors


# --- the rounds ---


def one_round(training: Training, pool: Pool, begin: float, walks: int) -> None:
    number, seed = len(training.done) + 1, training.state["seed"]
    woods = [wood_of(seed, number, place) for place in range(walks)]
    jobs = [(woods[n : n + TOGETHER], training.mind) for n in range(0, walks, TOGETHER)]
    fresh, everyone = Lessons(), list[Walked]()
    for lessons, some in pool.imap(some_walks, jobs):
        fresh.add(lessons)
        everyone += some
        # For each walk its place on every floor, and who ended it.
        ways = [[one.lanes, one.by] for one in some]
        training.add({"kind": "walks", "round": number, "walks": ways})
    late = number > 10
    training.lessons.add(fresh, KEEP[late])
    training.mind = fitted(training.lessons, training.mind, 1.0 if number <= 3 else 0.5, DARE[late])
    offered: Counter[str] = sum((one.offered for one in everyone), Counter())
    taken: Counter[str] = sum((one.taken for one in everyone), Counter())
    met: Counter[str] = sum((one.met for one in everyone), Counter())
    felled: Counter[str] = sum((one.felled for one in everyone), Counter())
    line = {
        "kind": "round",
        "round": number,
        "walks": walks,
        "won": sum(one.won for one in everyone),
        "floors": round(fmean(one.floors for one in everyone), 2),
        "cards": {key: [taken[key], offered[key]] for key in OFFERED},
        "foes": {kind: [felled[kind], met[kind]] for kind in FOES},
        "last": {"bundle": sorted(everyone[-1].bundle), "charms": everyone[-1].charms},
        "seconds": round(time.perf_counter() - begin, 1),
    }
    training.save(line)
    print(told(line), flush=True)


def test(training: Training, pool: Pool, begin: float) -> None:
    """The last walker, without trying things out, in woods that no round used."""
    tests = TESTS[:TOGETHER] if training.state["quick"] else TESTS
    ends = pool.map(one_test, [(wood, training.mind) for wood in tests], chunksize=5)
    number = len(training.done)
    line = {
        "kind": "test",
        "round": number,
        "walks": len(ends),
        "won": sum(won for won, _ in ends),
        "floors": round(fmean(floors for _, floors in ends), 2),
        **({} if training.state["quick"] else {"shipped": SHIPPED}),
        "further": command(training.folder, number + 10),
        "seconds": round(time.perf_counter() - begin, 1),
    }
    training.save(line)
    print(told(line), flush=True)


def told(line: Json) -> str:
    clock = f"{int(line['seconds']) // 60}:{int(line['seconds']) % 60:02}"
    result = (
        f"{line['won']:,} of {line['walks']:,} walks beat the Feller, {line['floors']:.1f} of {FLOORS} floors"
    )
    if line["kind"] == "test":
        return f"{clock}  In {line['walks']:,} woods that it never trained in: {result}"
    return f"{clock}  Round {line['round']:<3} {result}"


def command(folder: Path, rounds: int) -> str:
    """What to type to train further in this folder. The page shows it word for word."""
    words, folder = f"uv run python -m core.cli train wickerwood --rounds {rounds}", folder.resolve()
    if folder == REPOSITORY / "runs" / "wickerwood-training":
        return words
    if folder.is_relative_to(REPOSITORY):
        folder = folder.relative_to(REPOSITORY)
    return f"{words} --out {shlex.quote(folder.as_posix())}"


def train(training: Training, pool: Pool, rounds: int) -> None:
    begin = time.perf_counter() - training.state["seconds"]
    if not training.done:
        training.keep_mind()
    while len(training.done) < rounds:
        one_round(training, pool, begin, training.lines[0]["walks"])
    if training.lines[-1]["kind"] != "test":
        test(training, pool, begin)


# --- starting and stopping ---


def set_aside(folder: Path) -> None:
    """Nothing is deleted: the old training gets a number."""
    if folder.exists():
        number = next(n for n in range(1, 10_000) if not folder.with_name(f"{folder.name}-{n}").exists())
        print(f"The earlier training is now in {folder.rename(folder.with_name(f'{folder.name}-{number}'))}")


def deaf() -> None:
    """Only the first process hears Ctrl+C, and ends the others."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


@contextlib.contextmanager
def helpers() -> Iterator[Pool]:
    """Other processes. `Pool.terminate` alone can wait for ever, so what still runs after 5 s is killed."""
    pool = multiprocessing.Pool(initializer=deaf)
    try:
        yield pool
    finally:
        ending = threading.Thread(target=pool.terminate, daemon=True)
        ending.start()
        ending.join(5)
        for other in multiprocessing.active_children():
            other.kill()
            other.join()


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rounds", type=int, help=f"in all, default {ROUNDS}. More of them train further")
    parser.add_argument("--quick", action="store_true", help="one tiny round, to see that it works")
    parser.add_argument("--new", action="store_true", help="start again, and keep the earlier training")
    parser.add_argument("--seed", type=int, default=0, help="another number gives another training")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write to")
    args = parser.parse_args()
    if args.rounds is not None and args.rounds < 1:
        parser.error("--rounds must be at least 1")
    # A shell script starts background programs with Ctrl+C switched off.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    if args.new:
        set_aside(args.out)
    training = Training(args.out, args.seed, quick=args.quick)
    if training.done:
        print(f"Going on after round {len(training.done)}, from {args.out}")
        print(
            "\n".join(told(line) for line in training.lines if line["kind"] in ("round", "test")), flush=True
        )
    training.tell(max(args.rounds or (1 if args.quick else ROUNDS), len(training.done)))
    with helpers() as pool:
        try:
            train(training, pool, training.lines[0]["rounds"])
        except KeyboardInterrupt:
            deaf()  # a second one must not break off the clean end
            further = command(args.out, training.lines[0]["rounds"])
            training.add({"kind": "stop", "further": further})
            print(f"\nStopped. To go on after the last finished round:\n  {further}", flush=True)
            return
    print(f"To train it further:\n  {training.lines[-1]['further']}\nTo start again, add --new.")


if __name__ == "__main__":
    main()
