"""Trains a net in rounds, so that `../watch/learning_page.py` can show how a carrot learns to heal.

    uv run python -m core.cli train grow_a_carrot

A round is 200 small improvements as in `train.py`, about 40 seconds on one core. `net.json` in the folder is
the net after the last round, as the task wants it. Started again, it goes on where it stopped.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import signal
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from train import Training, measure, rate

SCHEMA = "carrot-training/1"
ROUNDS, IMPROVEMENTS = 45, 200


def replace(path: Path, body: bytes) -> None:
    """The old file or the new one, never a half of it."""
    other = path.with_suffix(".new")
    other.write_bytes(body)
    os.replace(other, path)


class Folder:
    """`rounds.jsonl` for the page, `net.json` for the task, and `state.pickle` to go on."""

    def __init__(self, path: Path, seed: int) -> None:
        self.path, self.seconds = path, 0.0
        self.lines: list[dict[str, Any]] = []
        self.training = Training(seed)
        path.mkdir(parents=True, exist_ok=True)
        state = path / "state.pickle"
        if state.is_file():
            # Written by this program into its own folder. Never open somebody else's.
            kept = pickle.loads(state.read_bytes())
            self.lines, self.seconds, self.training = kept["lines"], kept["seconds"], kept["training"]

    def save(self, line: dict[str, Any]) -> None:
        self.lines.append(line)
        kept = {"lines": self.lines, "seconds": self.seconds, "training": self.training}
        replace(self.path / "state.pickle", pickle.dumps(kept))
        replace(self.path / "net.json", json.dumps(line["net"]).encode())
        self.tell()

    def tell(self) -> None:
        replace(self.path / "rounds.jsonl", "".join(json.dumps(x) + "\n" for x in self.lines).encode())


def told(line: dict[str, Any]) -> str:
    clock = f"{int(line['seconds']) // 60}:{int(line['seconds']) % 60:02}"
    errors = "  ".join(f"{name} {line[name]:.4f}" for name in ("grown", "stayed", "healed"))
    return f"{clock}  Round {line['round']:<3} errors: {errors}"


def run(folder: Folder, rounds: int, improvements: int, carrots: int) -> None:
    training, begin = folder.training, time.perf_counter() - folder.seconds
    folder.tell()
    while len(folder.lines) < rounds:
        number = len(folder.lines) + 1
        for _ in range(improvements):
            training.improve(rate(number / rounds))
        folder.seconds = round(time.perf_counter() - begin, 1)
        numbers = training.numbers()
        line = {"schema": SCHEMA, "round": number, "rounds": rounds, "seconds": folder.seconds}
        folder.save(line | measure(numbers, carrots) | {"net": numbers})
        print(told(folder.lines[-1]), flush=True)


def set_aside(folder: Path) -> None:
    """Nothing is deleted: the old training gets a number."""
    if folder.exists():
        number = next(n for n in range(1, 10_000) if not folder.with_name(f"{folder.name}-{n}").exists())
        print(f"The earlier training is now in {folder.rename(folder.with_name(f'{folder.name}-{number}'))}")


def main() -> None:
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
    folder = Folder(args.out, args.seed)
    if folder.lines:
        print(f"Going on after round {len(folder.lines)}, from {args.out}", flush=True)
    try:
        run(
            folder,
            args.rounds or (2 if args.quick else ROUNDS),
            *((2, 1) if args.quick else (IMPROVEMENTS, 4)),
        )
    except KeyboardInterrupt:
        print("\nStopped. The same command goes on after the last finished round.", flush=True)
        return
    print(f"The net is in {args.out / 'net.json'}. More --rounds train it further, and --new starts again.")


if __name__ == "__main__":
    main()
