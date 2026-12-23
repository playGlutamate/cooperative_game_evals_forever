"""Trains a worm in small rounds, so that `../watch/crawl_page.py` can show how it learns.

    uv run python -m core.cli train teach_a_worm    # both, about a minute on four cores

It searches as `search.py` does. A round is ten steps of that search, so a seed gives the same worm on every
machine, only sooner or later. `numbers.json` in the folder is the best worm so far, as the task wants it.
"""

import argparse
import contextlib
import json
import multiprocessing
import os
import random
import shlex
import signal
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from search import CHECKS, NUMBERS, one_round, score  # noqa: E402

REPOSITORY = next(p for p in HERE.parents if (p / "core" / "cli.py").is_file())
SCHEMA = "worm-training/1"
ROUNDS, STEPS, CROWD, LIVES = 20, 10, 48, 6
TESTS = range(5_000_000, 5_001_000)  # the 1,000 open lives of the README


def replace(path, text):
    """The old file or the new one, never a half of it."""
    other = path.with_suffix(".new")
    other.write_text(text, encoding="utf-8")
    os.replace(other, path)


def dice(seed):
    """The first worm: numbers that nobody chose."""
    luck = random.Random(f"first worm {seed}")
    return [round(luck.gauss(0, 1), 4) for _ in range(NUMBERS)]


class Training:
    """What is known after the last finished round. A round that was cut off is lived again."""

    def __init__(self, folder, seed, quick):
        self.folder, self.lines = folder, []
        folder.mkdir(parents=True, exist_ok=True)
        try:
            state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {"schema": SCHEMA, "seed": seed, "quick": quick, "seconds": 0.0, "lines": 0, "rng": None}
            state |= {"centre": [0.0] * NUMBERS, "spread": [1.0] * NUMBERS}
        if state["schema"] != SCHEMA:
            raise SystemExit(f"{folder} holds another kind of training. Add --new to start again.")
        self.state, self.luck = state, random.Random(state["seed"])
        if state["rng"]:
            version, inner, gauss = state["rng"]
            self.luck.setstate((version, tuple(inner), gauss))
            text = (folder / "rounds.jsonl").read_text(encoding="utf-8")
            self.lines = [json.loads(line) for line in text.splitlines()[: state["lines"]]]

    @property
    def done(self):
        return [line for line in self.lines if line["kind"] == "round"]

    def tell(self, rounds):
        """The first line says how many rounds are planned. That changes when somebody trains further."""
        checks = [CHECKS[0], CHECKS[-1]]
        start = {"kind": "start", "schema": SCHEMA, "seed": self.state["seed"], "rounds": rounds}
        self.lines[:1] = [start | {"checks": checks, "cores": os.cpu_count()}]
        replace(self.folder / "rounds.jsonl", "".join(json.dumps(line) + "\n" for line in self.lines))

    def add(self, line):
        self.lines.append(line)
        with (self.folder / "rounds.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(line) + "\n")

    def save(self, line):
        """The line is written before the state, which says how many lines count."""
        self.add(line)
        best = max(self.done, key=lambda one: one["score"])
        replace(self.folder / "numbers.json", json.dumps(best["numbers"]) + "\n")
        self.state |= {"seconds": line["seconds"], "lines": len(self.lines), "rng": self.luck.getstate()}
        replace(self.folder / "state.json", json.dumps(self.state) + "\n")


def command(folder, rounds):
    """What to type to train further in this folder. The page shows it word for word."""
    words, folder = f"uv run python -m core.cli train teach_a_worm --rounds {rounds}", folder.resolve()
    if folder == REPOSITORY / "runs" / "teach_a_worm-training":
        return words
    if folder.is_relative_to(REPOSITORY):
        folder = folder.relative_to(REPOSITORY)
    return f"{words} --out {shlex.quote(folder.as_posix())}"


def told(line):
    clock = f"{int(line['seconds']) // 60}:{int(line['seconds']) % 60:02}"
    if line["kind"] == "test":
        return f"{clock}  The best worm on {line['lives']:,} new lives: {line['score']:.2f} bites in a life"
    text = f"{clock}  Round {line['round']:<3} {line['score']:.2f} bites in a life"
    return f"{text}, after {line['lives']:,} lives"


def train(training, pool, rounds):
    state, begin = training.state, time.perf_counter() - training.state["seconds"]
    steps, crowd, checks, tests = STEPS, CROWD, CHECKS, TESTS
    if state["quick"]:
        steps, crowd, checks, tests = 1, 12, CHECKS[:20], TESTS[:20]

    def line(kind, **more):
        return {"kind": kind, **more, "seconds": round(time.perf_counter() - begin, 1)}

    def finish(one):
        training.save(one)
        print(told(one), flush=True)

    if not training.done:
        worm = dice(state["seed"])
        finish(line("round", round=0, lives=0, score=round(score(pool, worm, checks), 3), numbers=worm))
    while (last := training.done[-1])["round"] < rounds:
        for _ in range(steps):
            state["centre"] = one_round(
                pool, training.luck, state["centre"], state["spread"], crowd, 10, LIVES
            )
        worm = [round(n, 4) for n in state["centre"]]
        now, lives = round(score(pool, worm, checks), 3), last["lives"] + steps * crowd * LIVES
        finish(line("round", round=last["round"] + 1, lives=lives, score=now, numbers=worm))
    if training.lines[-1]["kind"] != "test":
        best = max(training.done, key=lambda one: one["score"])
        result = round(score(pool, best["numbers"], tests), 3)
        further = command(training.folder, max(60, last["round"] + 40))
        finish(line("test", round=best["round"], lives=len(tests), score=result, further=further))


def set_aside(folder):
    """Nothing is deleted: the old training gets a number."""
    if folder.exists():
        number = next(n for n in range(1, 10_000) if not folder.with_name(f"{folder.name}-{n}").exists())
        print(f"The earlier training is now in {folder.rename(folder.with_name(f'{folder.name}-{number}'))}")


def deaf():
    """Only the first process hears Ctrl+C, and ends the others."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


@contextlib.contextmanager
def helpers():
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


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rounds", type=int, help=f"in all, default {ROUNDS}. More of them train further")
    parser.add_argument("--quick", action="store_true", help="tiny rounds, to see that it works")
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
    training = Training(args.out, args.seed, args.quick)
    if training.done:
        print(f"Going on after round {training.done[-1]['round']}, from {args.out}")
        print("\n".join(told(line) for line in training.lines[1:]), flush=True)
    training.tell(max(args.rounds or (1 if args.quick else ROUNDS), len(training.done) - 1))
    with helpers() as pool:
        try:
            train(training, pool, training.lines[0]["rounds"])
        except KeyboardInterrupt:
            deaf()  # a second one must not break off the clean end
            further = command(args.out, training.lines[0]["rounds"])
            training.add({"kind": "stop", "further": further})
            print(f"\nStopped. To go on after the last finished round:\n  {further}", flush=True)
            return
    print(f"Its 109 numbers are in {args.out / 'numbers.json'}")
    print(f"To train it further:\n  {training.lines[-1]['further']}\nTo start again, add --new.")


if __name__ == "__main__":
    main()
