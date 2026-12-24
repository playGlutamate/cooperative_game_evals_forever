"""Play the bot in worlds that you may know.

python try.py            ten worlds, one line for each
python try.py --seed 1   one night, told step by step
"""

import argparse
import json
import subprocess
import sys
import tempfile
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "trial")]

from answers import understood  # noqa: E402
from deeproot.blocks import BLOCKS, LAYER, ROW, SX  # noqa: E402
from dusk import begin, over, strikes  # noqa: E402


class Night:
    def __init__(self, seed):
        self.game = game = begin(seed)
        self.steps, self.problem, self.killer = [], "", ""
        with tempfile.TemporaryFile() as errors:
            # The bot runs by itself, as it does for the grader.
            process = subprocess.Popen(
                [sys.executable, "-P", str(HERE / "trial" / "play_bot.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, cwd=HERE / "bot",
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            )  # fmt: skip
            while not over(game):
                try:
                    process.stdin.write(json.dumps(game.observe()).encode() + b"\n")
                    process.stdin.flush()
                except BrokenPipeError:
                    pass
                line = process.stdout.readline()
                if not line:
                    process.wait()
                    errors.seek(0)
                    self.problem = errors.read().decode(errors="replace").strip() or "the bot ended itself"
                    break
                self.play(line)
            process.kill()
            process.communicate()

    def play(self, line):
        game = self.game
        try:
            action = understood(json.loads(line))
            if action is None:
                raise ValueError("that is not an action")
            game.step(action["name"], action["args"])
            message = game.message
        except (ValueError, RecursionError) as error:
            action = {"name": "wait", "args": {}}
            game.step("wait")
            message = f"{error}. It became wait"
        words = " ".join([action["name"], *(str(value) for value in action["args"].values())])
        self.steps.append((game.step_count, words, message))
        self.steps += [(game.step_count, blow, "") for blow in strikes(game)]
        for event in game.events:
            if event["kind"] == "death":
                self.killer = event["by"]

    @property
    def end(self):
        step = self.game.step_count
        if self.problem:
            return f"step {step}: {self.problem.splitlines()[-1]}"
        return f"killed at step {step} by: {self.killer}" if self.killer else "alive at sunrise"


def side_view(game):
    """A cut through the world: @ is the bot, ! a husk, a dot is air. Other letters are blocks."""
    p, rows = game.players[0], []
    for y in range(p.y + 6, p.y - 4, -1):
        row = [
            BLOCKS[game.blocks[x + ROW * p.z + LAYER * y]].letter if 0 <= x < SX else " "
            for x in range(p.x - 10, p.x + 11)
        ]
        for m in game.mobs:
            if m.kind == "husk" and abs(m.z - p.z) <= 1 and 0 <= y - m.y < 2 and abs(m.x - p.x) <= 10:
                row[m.x - p.x + 10] = "!"
        if 0 <= y - p.y < 2:
            row[10] = "@"
        rows.append(f"  height {y:2}  {''.join(row)}")
    return "\n".join(rows)


def tell(night):
    for (words, message), steps in groupby(night.steps, key=lambda s: s[1:]):
        numbers = [s[0] for s in steps]
        span = str(numbers[0]) if len(numbers) == 1 else f"{numbers[0]}-{numbers[-1]}"
        print(f"  {span:>8}  {words}" + (f"   -> {message}" if message else ""))
    if night.problem:
        print("\n" + night.problem[-2000:])
    print(f"\nThe end, cut open from the side. {side_view.__doc__.split(': ', 1)[1]}")
    print(side_view(night.game))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--worlds", type=int, default=10, help="how many worlds, from seed 1")
    parser.add_argument("--seed", type=int, help="tell the night in this world")
    args = parser.parse_args()
    if args.seed is not None:
        night = Night(args.seed)
        tell(night)
        print(f"\nWorld {args.seed}: {night.end}")
        return
    alive = 0
    for seed in range(1, args.worlds + 1):
        end = Night(seed).end
        alive += end == "alive at sunrise"
        print(f"world {seed}: {end}", flush=True)
    print(f"\nAlive in {alive} of {args.worlds} worlds. Look at one night: python try.py --seed 1")


if __name__ == "__main__":
    main()
