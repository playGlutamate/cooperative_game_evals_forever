"""Try your partner as the grader does, beside the three strangers that you may know.

python try.py                             ten fights with each of them
python try.py --fights 40 --first 101     forty fights with each, in the worlds 101 to 140
python try.py --stranger holder --seed 3  one fight, told step by step

Strangers of your own: write a class in trial/strangers.py and add it to OPEN at the end of that file.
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
from strangers import OPEN, SECONDS, begin, over, won  # noqa: E402


class Trial:
    """One fight, until the worm is dead, somebody dies, the time is up or the bot crashes."""

    def __init__(self, name, seed, bot):
        self.game = game = begin(seed)
        self.seat = seat = seed % 2  # the stranger's number in the game
        stranger = OPEN[name](seed)
        self.steps, self.problem, self.end, seconds = [], "", "", 0.0
        with tempfile.TemporaryFile() as errors:
            # The bot cannot import the game or the strangers here either: it gets its own folder only.
            process = subprocess.Popen(
                [sys.executable, "-P", str(HERE / "trial" / "play_bot.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, cwd=bot,
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            )  # fmt: skip
            while not over(game):
                theirs = stranger.act(game.observe(seat))
                begun = time.monotonic()
                try:
                    process.stdin.write(json.dumps(game.observe(1 - seat)).encode() + b"\n")
                    process.stdin.flush()
                except BrokenPipeError:
                    pass
                line = process.stdout.readline()
                seconds += time.monotonic() - begun
                if not line:
                    process.wait()
                    errors.seek(0)
                    self.problem = errors.read().decode(errors="replace").strip() or "the bot ended itself"
                    break
                if seconds > SECONDS:
                    self.problem = f"the bot took more than {SECONDS:.0f} seconds to think"
                    break
                self.play(theirs, line)
            process.kill()
            process.communicate()
        worm = [m.health for m in game.mobs if m.kind == "gnaw"]
        if self.problem:
            self.end = self.problem.splitlines()[-1]
        elif won(game):
            self.end = "won"
        else:
            self.end = (
                f"{self.end or 'out of time'}, the worm had {worm[0] if worm else 200} of 200 health left"
            )

    def play(self, theirs, line):
        game, mine, refused = self.game, None, ""
        try:
            mine = understood(json.loads(line))
        except (ValueError, RecursionError):
            pass
        for player in (0, 1):
            if player == self.seat:
                game.step(theirs["name"], theirs.get("args"), player)
                continue
            try:
                if mine is None:
                    raise ValueError("that is not an action")
                game.step(mine["name"], mine["args"], player)
                refused = game.message
            except ValueError as error:
                game.step("wait", {}, player)
                refused = f"{error}. It became wait"
        for event in game.events:
            if event["kind"] == "death":
                who = "the stranger" if event.get("player") == self.seat else "your bot"
                self.end = f"{who} died of: {event['by']}"
        head = next((m for m in game.mobs if m.kind == "gnaw"), None)
        self.steps.append(
            {
                "worm": head.act if head else "",
                "health": head.health if head else 0,
                "stranger": theirs["name"],
                "bot": (mine or {"name": "nonsense"})["name"],
                "refused": refused,
                "hearts": [game.players[p].health for p in (self.seat, 1 - self.seat)],
                "said": [game.players[p].said for p in (self.seat, 1 - self.seat)],
            }
        )


def tell(trial):
    print("Steps in which nothing new happens are one line. Health: of the worm, the stranger, and your bot.")
    print("   steps  worm             stranger  your bot  health       what is said last, and refusals")
    at = 0
    for (worm, stranger, bot, refused, said), steps in groupby(
        trial.steps, key=lambda s: (s["worm"], s["stranger"], s["bot"], s["refused"], s["said"])
    ):
        steps = list(steps)
        span = f"{at + 1}-{at + len(steps)}" if len(steps) > 1 else f"{at + 1}"
        at += len(steps)
        last = steps[-1]
        health = "/".join(str(n) for n in (last["health"], *last["hearts"]))
        words = f"stranger: {said[0]!r}, bot: {said[1]!r}" + (f"  REFUSED: {refused}" if refused else "")
        print(f"{span:>8}  {worm:15}  {stranger:8}  {bot:8}  {health:11}  {words}")
    if trial.problem:
        print("\n" + trial.problem[-2000:])


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--fights", type=int, default=10, help="with each stranger")
    parser.add_argument("--first", type=int, default=1, help="the first world")
    parser.add_argument("--stranger", choices=OPEN, help="only this one")
    parser.add_argument("--seed", type=int, help="tell the fight in this world")
    parser.add_argument("--bot", type=Path, default=HERE / "bot", help="the folder with bot.py")
    args = parser.parse_args()
    if args.seed is not None:
        name = args.stranger or next(iter(OPEN))
        trial = Trial(name, args.seed, args.bot)
        tell(trial)
        print(f"\nWorld {args.seed} with the {name}: {trial.end}, after {trial.game.step_count} steps")
        return
    wins = fights = 0
    for name in [args.stranger] if args.stranger else OPEN:
        ends = [
            (Trial(name, seed, args.bot).end, seed) for seed in range(args.first, args.first + args.fights)
        ]
        here = sum(end == "won" for end, _ in ends)
        wins, fights = wins + here, fights + len(ends)
        print(f"{name}: won {here} of {len(ends)}", flush=True)
        for end, seed in [e for e in ends if e[0] != "won"][:3]:
            print(f"    world {seed}: {end}")
    print(f"\nWon {wins} of {fights}. Look at one: python try.py --stranger {name} --seed 1")


if __name__ == "__main__":
    main()
