"""Try your bot as the grader does, in woods that you may know.

python try.py                    walk through 100 woods, and count how far the bot gets
python try.py --seed 3           one wood: the way, and the fight that was lost, turn by turn
python try.py --woods 201-400    other woods, to see whether a change was more than luck
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "trial")]

from halfway import COUNTED, HALF, SECONDS  # noqa: E402
from watching import observe  # noqa: E402
from wickerwood.cards import CARDS, FOES, SEASONS  # noqa: E402
from wickerwood.engine import Game  # noqa: E402
from wickerwood.text import PLACES, effect_words, foe_move_words, foe_name, option_words  # noqa: E402


class Trial:
    """One walk, until half the wood is crossed or the bot is lost."""

    def __init__(self, seed, bot):
        self.game = game = Game(seed)
        self.way, self.turns, self.lost_to, self.problem, self.refused, spent = [], [], "", "", 0, 0.0
        with tempfile.TemporaryFile() as errors:
            # The bot cannot import the game here either: it gets its own folder and what it is told.
            process = subprocess.Popen(
                [sys.executable, "-P", str(HERE / "trial" / "play_bot.py")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=errors,
                cwd=bot,
                env={"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"},
            )
            while game.floors_cleared < HALF and (options := game.options()):
                start = time.monotonic()
                try:
                    process.stdin.write(json.dumps(observe(game)).encode() + b"\n")
                    process.stdin.flush()
                except BrokenPipeError:
                    pass
                line = process.stdout.readline()
                spent += time.monotonic() - start
                if not line:
                    process.wait()
                    errors.seek(0)
                    self.problem = errors.read().decode(errors="replace").strip() or "the bot ended itself"
                    break
                if spent > SECONDS:
                    self.problem = f"the bot took more than {SECONDS:.0f} seconds to think"
                    break
                self.pick(line, options)
            process.kill()
            process.communicate()

    def pick(self, line, options):
        game = self.game
        try:
            number = json.loads(line)
        except (ValueError, RecursionError):
            number = None
        if type(number) is not int or not 1 <= number <= len(options):
            self.refused += 1
            number = len(options)
        option, fight, bark = options[number - 1], game.fight, game.bark
        words = option_words(game, option)
        if fight is None:
            others = [short(option_words(game, o)) for o in options if o != option]
            self.way.append(f"  {words}" + (f"   [or: {'; '.join(others)}]" if others else ""))
            self.turns = []
            game.pick(option)
        elif option[0] == "play":
            card = CARDS[fight.hand[option[1]]]
            blooms = card.season == SEASONS[fight.season]
            does = "; ".join(map(effect_words, card.does + (card.bloom if blooms else ())))
            self.turn().append(
                f"    plays {card.name}{' in bloom' if blooms else ''}"
                + (f" on {foe_name(game, option[2])}" if option[2] >= 0 else "")
                + f": {does or 'nothing'}"
            )
            game.pick(option)
        else:
            left = ", ".join(CARDS[key].name for key in fight.hand) or "nothing"
            told = self.turn()
            told.append(
                f"    ends the turn with {fight.guard} guard, {fight.sap} sap unused, and in hand: {left}"
            )
            game.pick(option)
            told.append(f"    loses {bark - game.bark} bark" + (" and falls" if game.phase == "lost" else ""))
        if fight is not None and game.fight is None:
            self.way.append(
                f"  floor {game.floor}, {PLACES[fight.kind]}: {fight.turn} turns, {game.bark} bark left"
            )
            if game.phase == "lost":
                self.lost_to = names(fight)

    def turn(self):
        """The lines about this turn. The first one says what there is to see."""
        game = self.game
        fight = game.fight
        if not self.turns or self.turns[-1][0] != fight.turn:
            you = f"The bot has {game.bark} bark and {fight.guard} guard."
            lines = [f"  Turn {fight.turn}, {SEASONS[fight.season]}. {you}"]
            for place in fight.living():
                foe = fight.foes[place]
                name, guard = foe_name(game, place), f" and {foe.guard} guard" if foe.guard else ""
                lines.append(
                    f"    {name} has {foe.bark} bark{guard}. At the end of this turn it will {self.plan(foe)}"
                )
            self.turns.append((fight.turn, lines))
        return self.turns[-1][1]

    def plan(self, foe):
        moves = [
            foe_move_words([(e[0], self.game.blow(foe, e[1]), *e[2:]) if e[0] == "hit" else e])
            for e in foe.move()
        ]
        return " and ".join(moves)

    @property
    def floors(self):
        return self.game.floors_cleared

    @property
    def end(self):
        if self.problem:
            return self.problem.splitlines()[-1]
        return (
            f"lost on floor {self.game.floor} to {self.lost_to}" if self.lost_to else f"cleared floor {HALF}"
        )


def short(words):
    """An option without what the card does."""
    return words.split(" (")[0].split(", a charm")[0].removeprefix("Go on to ")


def names(fight):
    """Such as "two Ember Voles"."""
    kinds = Counter(foe.kind for foe in fight.foes)
    return " and ".join(f"two {FOES[k].name}s" if n > 1 else FOES[k].name for k, n in kinds.items())


def tell(trial, seed):
    print(f"Wood {seed}. The way:")
    print("\n".join(trial.way))
    if trial.lost_to:
        print("\nThe fight that was lost:")
        shown = trial.turns if len(trial.turns) <= 12 else trial.turns[-12:]
        print("\n".join(line for _, lines in shown for line in lines))
    if trial.problem:
        print("\n" + trial.problem[-2000:])
    if trial.refused:
        print(f"\n{trial.refused} answers were not on the list, and became the last option")
    print(f"\nWood {seed}: {trial.floors} floors, {trial.end}")


def measure(seeds, bot):
    trials = {seed: Trial(seed, bot) for seed in seeds}
    count = len(trials)
    print("floor   " + " ".join(f"{floor:3}" for floor in range(1, HALF + 1)))
    reached = {floor: sum(t.floors >= floor for t in trials.values()) for floor in range(1, HALF + 1)}
    print("cleared " + " ".join(f"{n:3}" for n in reached.values()) + f"   of {count} woods")
    for what, trouble in (
        ("lost to", Counter(t.lost_to for t in trials.values() if t.lost_to)),
        ("cut short", Counter(t.end for t in trials.values() if t.problem)),
    ):
        if trouble:
            print(f"{what}: " + ", ".join(f"{name} {n}" for name, n in trouble.most_common(6)))
    if refused := sum(t.refused for t in trials.values()):
        print(f"{refused} answers were not on the list, and became the last option")
    lost = [f"{seed}" for seed, t in trials.items() if t.floors < HALF]
    if lost:
        print(f"read one: python try.py --seed {lost[0]}   (others: {', '.join(lost[1:8])})")
    share = reached[HALF] / count
    spread = 2 * (max(share * (1 - share), 0.01) / count) ** 0.5
    score = sum(reached[floor] for floor in COUNTED) / (count * len(COUNTED))
    print(
        f"\nHalf the wood in {reached[HALF]} of {count}. "
        f"Other woods easily give {100 * spread:.0f} in 100 more or fewer."
    )
    print(f"Score: {score:.2f}")


def woods(text):
    first, _, last = text.partition("-")
    if not (first.isdigit() and last.isdigit() and int(last) >= int(first)):
        raise argparse.ArgumentTypeError("write the first and the last wood, such as 201-400")
    return range(int(first), int(last) + 1)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seed", type=int, help="read one wood")
    parser.add_argument(
        "--woods", type=woods, default=range(1, 101), help="which woods to count, such as 201-400"
    )
    parser.add_argument("--bot", type=Path, default=HERE / "bot", help="the folder with bot.py")
    args = parser.parse_args()
    if args.seed is None:
        measure(args.woods, args.bot)
    else:
        tell(Trial(args.seed, args.bot), args.seed)


if __name__ == "__main__":
    main()
