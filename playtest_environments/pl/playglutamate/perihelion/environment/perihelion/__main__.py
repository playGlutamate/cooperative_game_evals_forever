"""Command line: serve the playable page, or fly launches headlessly and print the result."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from interfaces.environment import Action
from perihelion.env import LEVELS, PerihelionEnv
from perihelion.server import DEFAULT_PORT, serve


def parse_launches(text: str) -> list[tuple[float, float]]:
    """Read `angle,power` pairs separated by spaces, such as `-30,20 45,60`."""
    launches = []
    for pair in text.split():
        angle, power = pair.split(",")
        launches.append((float(angle), float(power)))
    return launches


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="perihelion", description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    parser.add_argument(
        "--level", type=int, default=1, choices=range(1, len(LEVELS) + 1), help="where to begin"
    )
    parser.add_argument(
        "--launch",
        metavar="PAIRS",
        help='fly without a server, as "angle,power" pairs. Moves on when a level is cleared',
    )
    parser.add_argument("--gif", type=Path, metavar="FILE", help="also film the launches")
    args = parser.parse_args(argv)
    if args.launch is None:
        if args.gif:
            parser.error("--gif needs --launch")
        serve(args.port, args.level)
        return
    env = PerihelionEnv(args.level)
    try:
        launches = parse_launches(args.launch)
        for angle, power in launches:
            env.step(Action("next"))
            env.step(Action("launch", args={"angle": angle, "power": power}))
        if args.gif:
            from perihelion.film import write_gif

            write_gif(args.gif, launches, args.level)
    except ValueError as error:
        parser.error(f"bad launches: {error}")
    print(json.dumps(env.state()))


if __name__ == "__main__":
    main()
