"""Play in the terminal by typing numbers, or make a list of picks and print where they lead."""

from __future__ import annotations

import argparse

from interfaces import Action, Status
from wickerwood.env import PICK, Wickerwood
from wickerwood.text import RULES


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="wickerwood", description=__doc__)
    parser.add_argument("--seed", type=int, default=0, help="another wood")
    parser.add_argument("--moves", help="the numbers to pick, such as 1,2,1, then print the game and stop")
    args = parser.parse_args(argv)
    game = Wickerwood()
    game.reset(args.seed)
    if args.moves is not None:
        for number in args.moves.split(","):
            if not number.strip().isdigit():
                parser.error(f"{number!r} is not a number. Write them like 1,2,1")
            if message := game.step(Action(PICK, args={"number": int(number)})).message:
                parser.error(message)
        print(game.describe())
        return
    print(RULES)
    try:
        while game.status() is Status.PLAYING:
            print(f"\n{'-' * 72}\n{game.describe()}")
            typed = input("> ").strip()
            number = int(typed) if typed.isdigit() else None
            if message := game.step(Action(PICK, args={"number": number})).message:
                print("Type one of the numbers. Ctrl+C stops." if number is None else message)
        print(f"\n{game.describe()}")
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
