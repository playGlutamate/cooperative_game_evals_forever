"""Command line: serve the playable page, or run moves headlessly and print the final state."""

from __future__ import annotations

import argparse
import json
import sys

from carrot_count_sheep.env import CarrotCountSheepEnv
from carrot_count_sheep.server import DEFAULT_PORT, serve
from interfaces.environment import Action
from interfaces.serialization import JsonObject

LETTERS = {"U": "up", "D": "down", "L": "left", "R": "right", "Z": "undo", "X": "restart"}


def parse_moves(text: str) -> list[Action]:
    """Read letters such as `URRZ`, or a JSON list of action names and `{"name", "player"}` objects."""
    text = text.strip()
    if text.startswith("["):
        items = json.loads(text)
        return [Action(item) if isinstance(item, str) else Action.from_json(item) for item in items]
    letters = "".join(text.split()).upper()
    if unknown := sorted(set(letters) - set(LETTERS)):
        raise ValueError(f"unknown move {unknown[0]!r}: use {' '.join(LETTERS)}")
    return [Action(LETTERS[letter]) for letter in letters]


def play(actions: list[Action]) -> JsonObject:
    env = CarrotCountSheepEnv()
    for action in actions:
        env.step(action)
    return env.view()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="carrot_count_sheep", description=__doc__)
    parser.add_argument("--moves", help="run these moves without a server; `-` reads them from stdin")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    args = parser.parse_args(argv)
    if args.moves is None:
        serve(args.port)
        return
    try:
        state = play(parse_moves(sys.stdin.read() if args.moves == "-" else args.moves))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(f"bad moves: {error}")
    print(json.dumps(state))


if __name__ == "__main__":
    main()
