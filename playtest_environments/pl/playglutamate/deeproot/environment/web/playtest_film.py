"""Turns a playtest of Deeproot into a film: the run's own steps, played again by the game.

    uv run python playtest_film.py RUN --film film.json --page film.html

RUN is a folder that `playtester run` wrote. If the player began again, `--game 2` takes the second try.
`--actions` writes the steps alone, as `../play.py replay` reads them.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from live import Game, Recorder, build_page


def read_run(run: Path, player: str = "") -> list[tuple[int, list[dict[str, Any]]]]:
    """The world and the steps of every try of one player, the first one if nobody is named."""
    tries: list[tuple[int, list[dict[str, Any]]]] = []
    number = None
    for line in (run / "transcript.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        order = entry.get("state") or {}
        if entry["type"] != "step" or "seed" not in order:
            continue
        player = player or entry["player"]
        if entry["player"] != player:
            continue
        if order["game"] != number:
            number = order["game"]
            tries.append((order["seed"], []))
        steps = tries[-1][1]
        # A look that did nothing new shows the last order again.
        if order["from"] > len(steps):
            raise ValueError(f"steps {len(steps)} to {order['from']} are missing in {run}")
        steps[order["from"] :] = order["actions"]
    return tries


def play_again(seed: int, steps: list[dict[str, Any]], by: str = "") -> dict[str, Any]:
    game = Game(seed)
    recorder = Recorder(game)
    for step in steps:
        game.step(step["name"], step.get("args"))
        recorder.frame()
    film: dict[str, Any] = recorder.film()
    return film | ({"by": by} if by else {})


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("run", type=Path, help="the folder of the run")
    parser.add_argument("--player", default="", help="whose game, if there were several")
    parser.add_argument("--game", type=int, help="which try, from 1. The longest if left out")
    parser.add_argument("--film", type=Path, help="write the film, deeproot-film/1")
    parser.add_argument("--page", type=Path, help="write a page that plays it in 3D")
    parser.add_argument("--actions", type=Path, help="write only the steps")
    parser.add_argument("--by", default="", help="who played, for the title")
    args = parser.parse_args()
    tries = read_run(args.run, args.player)
    if not tries:
        sys.exit(f"there are no steps of Deeproot in {args.run}")
    if args.game is not None and not 1 <= args.game <= len(tries):
        sys.exit(f"there are {len(tries)} tries in this run")
    seed, steps = max(tries, key=lambda one: len(one[1])) if args.game is None else tries[args.game - 1]
    film = play_again(seed, steps, args.by)
    data = json.dumps(film, separators=(",", ":"))
    if args.film:
        args.film.write_text(data, encoding="utf-8")
    if args.page:
        args.page.write_text(build_page(data.encode(), args.by), encoding="utf-8")
    if args.actions:
        args.actions.write_text(json.dumps(steps), encoding="utf-8")
    result = film["result"]
    reached = ", ".join(result["milestones"]) or "nothing yet"
    print(f"Seed {seed}, {result['steps']} steps, {result['status']}: {reached}")


if __name__ == "__main__":
    main()
