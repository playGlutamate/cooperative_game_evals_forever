"""How often does a partner win beside each hidden stranger? In worlds that the grader does not use.

    uv run python baselines/measure.py --games 50 Mirror AlwaysHolds path/to/bot

A name is one of partners.py, or `pair` or `partner` of the reference bot. A path is a folder with bot.py.
"""

import argparse
import importlib.util
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK, GAME = HERE.parent / "task", HERE.parents[2]
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [
    str(p)
    for p in (
        REPOSITORY,
        GAME / "environment",
        TASK / "shared",
        TASK / "verifier",
        TASK / "workspace/bot",
        HERE,
    )
]

from hidden import HIDDEN  # noqa: E402
from partners import PARTNERS  # noqa: E402
from strangers import OPEN, begin, over, won  # noqa: E402

FIRST = 7_000_000  # the first open world


def partner(name):
    if name in PARTNERS:
        return PARTNERS[name]()
    if name in ("pair", "partner"):
        sys.path.insert(0, str(GAME / "reference_bot"))
        import pair
        import partner

        class Pair(pair.Agreeing):
            """Straight to the fight: its plan for the whole game would first look for tools of stone."""

            def plan(self):
                return self.share()

        return partner.Partner() if name == "partner" else Pair(partner.numbers())
    if name not in sys.path:  # its own fighter.py and other files, also in place of those of another bot
        for file in Path(name).glob("*.py"):
            if file.stem != "bot":
                sys.modules.pop(file.stem, None)
        sys.path.insert(0, name)
    spec = importlib.util.spec_from_file_location("some_bot", Path(name) / "bot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Bot()


def play(job):
    name, kind, seed = job
    game, thought = begin(seed), 0.0
    seat = seed % 2
    stranger, bot = {**OPEN, **HIDDEN}[kind](seed), partner(name)
    while not over(game):
        seen = [game.observe(0), game.observe(1)]
        begun = time.perf_counter()
        mine = bot.act(seen[1 - seat])
        thought += time.perf_counter() - begun
        theirs = stranger.act(seen[seat])
        for player, action in enumerate((theirs, mine) if seat == 0 else (mine, theirs)):
            game.step(action["name"], action.get("args"), player)
    dead = next((e["player"] for e in game.events if e["kind"] == "death" and "player" in e), None)
    how = "won" if won(game) else "time" if dead is None else "stranger" if dead == seat else "partner"
    return how, thought, game.step_count


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--games", type=int, default=50, help="with each stranger")
    parser.add_argument("--open", action="store_true", help="the open strangers in place of the hidden ones")
    parser.add_argument("--first", type=int, default=FIRST)
    parser.add_argument("partners", nargs="+")
    args = parser.parse_args()
    kinds = list(OPEN if args.open else HIDDEN)
    print("wins of 100 with each stranger, then all")
    print(" " * 14 + " ".join(f"{kind[:9]:>9}" for kind in kinds))
    with Pool() as pool:
        for name in args.partners:
            shares, ends, longest = [], [], 0.0
            for kind in kinds:
                jobs = [(name, kind, args.first + n) for n in range(args.games)]
                played = pool.map(play, jobs, chunksize=2)
                shares.append(sum(how == "won" for how, _, _ in played) / args.games)
                ends += [how for how, _, _ in played]
                longest = max(longest, *(thought for _, thought, _ in played))
            lost = ", ".join(
                f"{how} {100 * ends.count(how) / len(ends):.0f}" for how in ("stranger", "partner", "time")
            )
            row = " ".join(f"{100 * share:9.0f}" for share in shares)
            print(f"{name[-13:]:14}{row}", flush=True)
            print(
                f"{'':14}all {100 * sum(shares) / len(shares):.1f}. Lost by the death of: {lost}. "
                f"Longest thinking {longest:.1f} s",
                flush=True,
            )


if __name__ == "__main__":
    main()
