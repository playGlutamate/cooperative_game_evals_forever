"""Try your bot as the grader does, on islands that you may know.

python try.py               ten islands, one line for each
python try.py --islands 50  islands 1 to 50
python try.py --island 3    one island: what was made and what was spoiled, and its true rules
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "trial")]

from deeproot.blocks import MILESTONES  # noqa: E402
from island import Island, rules_of  # noqa: E402
from understanding import action_of  # noqa: E402

SECONDS = 60.0


class Trial:
    """One game, until it is won or lost or the bot stops."""

    def __init__(self, number: int, folder: Path) -> None:
        self.game = game = Island(number, rules_of(number))
        self.story: list[str] = []
        self.told = ""
        self.end, self.seconds, self.spoiled = "", 0.0, 0
        with tempfile.TemporaryFile() as errors:
            # The bot cannot import the game here either: it gets its own folder and what it is told.
            process = subprocess.Popen(
                [sys.executable, "-P", str(HERE / "trial" / "play_bot.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, cwd=folder,
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            )  # fmt: skip
            assert process.stdin and process.stdout
            while game.status == "playing" and not self.end:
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
                    self.end = errors.read().decode(errors="replace").strip() or "the bot ended itself"
                elif self.seconds > SECONDS:
                    self.end = f"the bot took more than {SECONDS:.0f} seconds to think"
                else:
                    self.play(line)
            process.kill()
            process.communicate()

    def play(self, line: bytes) -> None:
        game = self.game
        try:
            action = action_of(json.loads(line))
            if action is None:
                raise ValueError("that is not an action")
            game.step(action["name"], action["args"])
        except (ValueError, RecursionError) as error:
            game.step("wait")
            self.note(f"{error}. It became wait")
            return
        said = game.message
        if "spoiled" in said:
            self.spoiled += 1
        if action["name"] == "craft" and ("spoiled" in said or not said):
            put_in = ", ".join(f"{n} {name}" for name, n in action["args"]["use"].items())
            self.note(f"{action['args']['item']} from {put_in}: {said.partition(' spoiled: ')[2] or 'made'}")
        elif said.endswith(("too weak", "you ill")):
            self.note(said)
        for event in game.events:
            if event["kind"] == "milestone":
                self.note(f"*** {event['name']}")
            if event["kind"] == "death":
                self.end = f"killed by: {event['by']}"

    def note(self, text: str) -> None:
        """Equal ones in a row are told once."""
        if text != self.told:
            self.story.append(f"{self.game.step_count:>6}  {text}")
        self.told = text

    def line(self) -> str:
        game, end = self.game, self.end.splitlines()[-1] if self.end else "won"
        return (
            f"{len(game.milestones)} of {len(MILESTONES)} milestones, step {game.step_count}, "
            f"{self.spoiled} spoiled, {self.seconds:.0f} s: {end}"
        )


def told(rules: Any) -> str:
    lines = [
        f"  {item}: {', '.join(f'{n} {k}' for k, n in use.items())}" for item, use in rules.recipes.items()
    ]
    lines.append(
        "  picks (1 wood, 2 stone, 3 iron): " + ", ".join(f"{k} {n}" for k, n in rules.tiers.items())
    )
    lines.append("  food: " + ", ".join(f"{k} {n or 'makes ill'}" for k, n in rules.food.items()))
    return "\n".join([*lines, f"  dusk: {rules.dusk}"])


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--islands", type=int, default=10, help="how many islands, from number 1")
    parser.add_argument("--island", type=int, help="look at one island")
    parser.add_argument("--bot", type=Path, default=HERE / "bot", help="the folder with bot.py")
    args = parser.parse_args()
    if args.island is not None:
        trial = Trial(args.island, args.bot)
        print("\n".join(trial.story))
        if trial.end:
            print("\n" + trial.end[-2000:])
        print(f"\nThe true rules of island {args.island}:\n{told(trial.game.rules)}\n\n{trial.line()}")
        return
    wins = 0
    for number in range(1, args.islands + 1):
        trial = Trial(number, args.bot)
        wins += trial.game.status == "won"
        print(f"{number:4}  {trial.line()}", flush=True)
    print(f"\nWon {wins} of {args.islands}. Look at one: python try.py --island 1")


if __name__ == "__main__":
    main()
