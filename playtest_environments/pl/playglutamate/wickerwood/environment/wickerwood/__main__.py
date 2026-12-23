"""Play in the terminal by typing numbers, on a page with `--port`, or print where a list of picks leads."""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

from interfaces import Action, Status
from wickerwood.env import PICK, Wickerwood
from wickerwood.text import RULES

WEB = Path(__file__).resolve().parent.parent / "web"


def serve_page(port: int, seed: int | None) -> None:
    """The page is a folder of its own, `web/`, whose `server.py` has `serve(port, seed)`."""
    if not (WEB / "server.py").is_file():
        sys.exit("Wickerwood has no page yet. Leave out --port to play in the terminal.")
    sys.path.insert(0, str(WEB))
    importlib.import_module("server").serve(port, seed)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="wickerwood", description=__doc__)
    parser.add_argument("--seed", type=int, help="another wood; 0 if left out")
    parser.add_argument("--port", type=int, help="serve a page on this machine instead")
    parser.add_argument("--moves", help="the numbers to pick, such as 1,2,1, then print the game and stop")
    args = parser.parse_args(argv)
    if args.port is not None and args.moves is None:
        serve_page(args.port, args.seed)
        return
    game = Wickerwood()
    game.reset(args.seed or 0)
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
