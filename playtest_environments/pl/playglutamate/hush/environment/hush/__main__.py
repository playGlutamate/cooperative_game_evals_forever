"""Command line: serve the playable page, or run orders headlessly and print the final state."""

from __future__ import annotations

import argparse
import json
import sys

from hush.env import HushEnv
from hush.server import DEFAULT_PORT, serve
from interfaces.environment import Action
from interfaces.serialization import JsonObject


def parse_orders(text: str) -> list[Action]:
    """A JSON list of order names and `{"name", "args"}` objects."""
    items = json.loads(text)
    if not isinstance(items, list):
        raise TypeError("expected a JSON list")
    return [Action(item) if isinstance(item, str) else Action.from_json(item) for item in items]


def play(actions: list[Action]) -> JsonObject:
    env = HushEnv()
    for number, action in enumerate(actions, 1):
        result = env.step(action)
        if not result.changed:
            raise ValueError(f"order {number} ({action.name}) was refused: {result.message}")
    return env.state()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hush", description=__doc__)
    parser.add_argument(
        "--orders", help="run this JSON list of orders without a server; `-` reads it from stdin"
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    args = parser.parse_args(argv)
    if args.orders is None:
        serve(args.port)
        return
    try:
        state = play(parse_orders(sys.stdin.read() if args.orders == "-" else args.orders))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(f"bad orders: {error}")
    print(json.dumps(state))


if __name__ == "__main__":
    main()
