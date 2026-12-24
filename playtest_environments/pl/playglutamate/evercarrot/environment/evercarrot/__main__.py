"""Command line: serve the playable page, or make some moves and print what is left of the carrot."""

from __future__ import annotations

import argparse
import json

from evercarrot.env import EvercarrotEnv
from evercarrot.server import DEFAULT_PORT, serve
from interfaces.environment import Action

LETTERS = {"U": "up", "D": "down", "L": "left", "R": "right", "B": "bite", "W": "wait", "X": "restart"}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="evercarrot", description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    parser.add_argument("--moves", help="U D L R move the mouth, B bites, W waits and X restarts")
    args = parser.parse_args(argv)
    if args.moves is None:
        serve(args.port)
        return
    env = EvercarrotEnv()
    for letter in args.moves.upper().replace(" ", ""):
        if letter not in LETTERS:
            parser.error(f"unknown move {letter!r}. Use {' '.join(LETTERS)}")
        env.step(Action(LETTERS[letter]))
    print(json.dumps(env.state()))


if __name__ == "__main__":
    main()
