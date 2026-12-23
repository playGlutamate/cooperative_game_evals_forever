"""Play in the browser, or give orders on the command line and read the island as text."""

from __future__ import annotations

import argparse
import json
import sys

from .env import Neapholm, read_order
from .server import DEFAULT_PORT, serve
from .text import RULES, describe


def main() -> None:
    parser = argparse.ArgumentParser(prog="neapholm", description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=0, help="every seed is another island")
    parser.add_argument(
        "--orders", help='print the island after these orders, such as "field D5, comb, sleep"'
    )
    parser.add_argument("--moves", help="the same orders, but print the state as JSON")
    args = parser.parse_args()
    orders = args.orders if args.moves is None else args.moves
    if orders is None:
        serve(args.port, args.seed)
        return
    game = Neapholm()
    game.reset(args.seed)
    if args.moves is None:
        print(RULES, end="\n\n")
    for line in filter(None, (part.strip() for part in orders.split(","))):
        action = read_order(line)
        if action is None:
            raise SystemExit(f"{line!r} is not an order")
        result = game.step(action)
        if not result.changed:
            print(f"{line}: {result.message}", file=sys.stderr if args.moves is not None else None)
    print(describe(game.island) if args.moves is None else json.dumps(game.state()))


if __name__ == "__main__":
    main()
