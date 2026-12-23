"""Try your bot as the grader does, in worlds that you may know.

python try.py              ten worlds, one line for each
python try.py --worlds 50  worlds 1 to 50
python try.py --seed 3     one world: what the bot did, and a picture of how it ended in last.png
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "trial")]

from answers import understood  # noqa: E402
from deeproot.blocks import BLOCKS, LAYER, ROW, SX, SY  # noqa: E402
from deeproot.engine import Game  # noqa: E402
from goals import DAWN, GOALS, SECONDS  # noqa: E402
from picture import png  # noqa: E402

BEFORE = 40  # steps before the end, for the second moment of the picture


class Trial:
    """One game until dawn, or until the bot dies or crashes."""

    def __init__(self, seed, bot):
        self.game = game = Game(seed)
        self.steps, self.killer, self.problem, self.seconds, moments = [], "", "", 0.0, []
        with tempfile.TemporaryFile() as errors:
            # The bot cannot import the game here either: it gets its own folder and what it is told.
            process = subprocess.Popen(
                [sys.executable, "-P", str(HERE / "trial" / "play_bot.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, cwd=bot,
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            )  # fmt: skip
            while game.status == "playing" and game.step_count < DAWN:
                start = time.monotonic()
                try:
                    process.stdin.write(json.dumps(game.observe()).encode() + b"\n")
                    process.stdin.flush()
                except BrokenPipeError:
                    pass
                line = process.stdout.readline()
                self.seconds += time.monotonic() - start
                if not line:
                    process.wait()
                    errors.seek(0)
                    self.problem = errors.read().decode(errors="replace").strip() or "the bot ended itself"
                    break
                if self.seconds > SECONDS:
                    self.problem = f"the bot took more than {SECONDS:.0f} seconds to think"
                    break
                self.play(line)
                moments.append(json.dumps(game.to_json()))
            process.kill()
            process.communicate()
        picked = sorted({min(360, len(moments) - 1), max(0, len(moments) - BEFORE), len(moments) - 1})
        self.moments = [Game.from_json(json.loads(moments[n])) for n in picked] if moments else [game]

    def play(self, line):
        game = self.game
        try:
            action = understood(json.loads(line))
        except (ValueError, RecursionError):
            action = None
        try:
            if action is None:
                raise ValueError("that is not an action")
            game.step(action["name"], action["args"])
            message = game.message
        except ValueError as error:
            game.step("wait")
            message = f"{error}. It became wait"
        did = action or {"name": "nonsense", "args": {}}
        words = " ".join([did["name"], *(str(value) for value in did["args"].values())])
        self.steps.append((game.step_count, words, message))
        for event in game.events:
            if event["kind"] == "death":
                self.killer = event["by"]

    @property
    def reached(self):
        return [goal for goal in GOALS if goal in self.game.latched]

    @property
    def end(self):
        step = self.game.step_count
        if self.problem:
            return f"step {step}: {self.problem.splitlines()[-1]}"
        return f"killed at step {step} by: {self.killer}" if self.killer else "alive at dawn"


def side_view(game):
    """The same as the right half of the picture, in letters."""
    p = game.players[0]
    rows = []
    for y in range(p.y + 7, p.y - 8, -1):
        row = [" "] * 31
        for x in range(max(0, p.x - 15), min(SX, p.x + 16)):
            if 0 <= y < SY:
                row[x - p.x + 15] = BLOCKS[game.blocks[x + ROW * p.z + LAYER * y]].letter
        for m in game.mobs:
            tall = 2 if m.kind == "husk" else 1
            if abs(m.z - p.z) <= 1 and 0 <= y - m.y < tall and abs(m.x - p.x) <= 15:
                row[m.x - p.x + 15] = "!" if m.kind == "husk" else "m"
        if 0 <= y - p.y < 2:
            row[15] = "@"
        rows.append(f"{y:3} {''.join(row)}")
    return "\n".join(rows)


def tell(trial, picture):
    print("What it did. Equal steps in a row are one line, and the longest story is cut in the middle:")
    told = []
    for (words, message), steps in groupby(trial.steps, key=lambda s: s[1:]):
        numbers = [s[0] for s in steps]
        span = str(numbers[0]) if len(numbers) == 1 else f"{numbers[0]}-{numbers[-1]}"
        told.append(f"  {span:>8}  {words}" + (f"   -> {message}" if message else ""))
    print("\n".join(told if len(told) <= 70 else [*told[:40], "       ...", *told[-30:]]))
    if trial.problem:
        print("\n" + trial.problem[-2000:])
    p = trial.game.players[0]
    print(f"\nThe end, seen from the side ({p.x}, {p.y}, {p.z}). @ is the bot, ! a husk. Letters: blocks.py")
    print(side_view(trial.game))
    print(f"health {p.health}, food {p.food}, carried {dict(p.inventory)}")
    picture.write_bytes(png(trial.moments))
    steps = ", ".join(str(game.step_count) for game in trial.moments)
    print(f"\n{picture.name}: one row for each of the steps {steps}. Left: from above. Right: from the side.")
    print("Blue is the bot, red are husks, yellow is a workbench, purple is the living root.")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--worlds", type=int, default=10, help="how many worlds, from seed 1")
    parser.add_argument("--seed", type=int, help="look at one world")
    parser.add_argument("--bot", type=Path, default=HERE / "bot", help="the folder with bot.py")
    args = parser.parse_args()
    if args.seed is not None:
        trial = Trial(args.seed, args.bot)
        tell(trial, Path.cwd() / "last.png")
        print(f"\nWorld {args.seed}: {len(trial.reached)} of {len(GOALS)} goals, {trial.end}")
        return
    count = dict.fromkeys(GOALS, 0)
    complete = 0
    for seed in range(1, args.worlds + 1):
        trial = Trial(seed, args.bot)
        for goal in trial.reached:
            count[goal] += 1
        complete += len(trial.reached) == len(GOALS)
        marks = "  ".join(f"{'yes' if goal in trial.reached else '-':^{len(goal)}}" for goal in GOALS)
        if seed == 1:
            print("world  " + "  ".join(GOALS) + "  end")
        print(f"{seed:5}  {marks}  {trial.end}", flush=True)
    print("total  " + "  ".join(f"{number:^{len(goal)}}" for goal, number in count.items()))
    print(
        f"\nAll {len(GOALS)} goals in {complete} of {args.worlds} worlds. Look at one: python try.py --seed 1"
    )


if __name__ == "__main__":
    main()
