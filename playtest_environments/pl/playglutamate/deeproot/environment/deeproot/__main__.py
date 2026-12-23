"""Command line: replay actions, then write the final state, a film or a picture. Or measure the speed."""

from __future__ import annotations

import argparse
import importlib
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

from deeproot.engine import DIRECTIONS, Game
from deeproot.film import Recorder


def play(seed: int, actions: list[Any]) -> tuple[Game, Recorder]:
    """Each step is one action or, with several players, the list of what everybody does."""
    game = Game(seed, len(actions[0]) if actions and isinstance(actions[0], list) else 1)
    recorder = Recorder(game)
    for action in actions:
        if game.status != "playing":
            break
        for player, one in enumerate(action if isinstance(action, list) else [action]):
            game.step(str(one["name"]), one.get("args"), player)
        recorder.frame()
    return game, recorder


def write_film(recorder: Recorder, path: Path) -> None:
    path.write_text(json.dumps(recorder.film(), separators=(",", ":")) + "\n", encoding="utf-8")


def bench(steps: int = 40_000) -> str:
    """Random play, without pictures or saved states: what training pays for each step."""
    rng = random.Random(0)
    names = ("move", "move", "move", "mine", "mine", "attack", "place", "craft")
    plan = [(rng.choice(names), rng.choice(list(DIRECTIONS))) for _ in range(steps)]
    game, seed = Game(0), 0
    start = time.perf_counter()
    for name, way in plan:
        if game.status != "playing":
            seed += 1
            game = Game(seed)
        game.step(name, {"dir": way} if name == "move" else {})
    alone = time.perf_counter() - start
    start = time.perf_counter()
    for _ in range(5000):
        game.observe()
    looks = 5000 / (time.perf_counter() - start)
    return f"{steps / alone:,.0f} steps a second, new worlds included; {looks:,.0f} observations a second"


def serve(port: int) -> None:
    file = Path(__file__).resolve().parent.parent / "web" / "live.py"
    if not file.is_file():
        raise SystemExit("the live page, web/live.py, is not in this copy of the repository yet")
    sys.path.insert(0, str(file.parent))
    importlib.import_module("live").serve(port)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="deeproot", description=__doc__)
    parser.add_argument("--port", type=int, help="play in the browser, on this port")
    commands = parser.add_subparsers(dest="command")
    replay = commands.add_parser("replay", help="play a list of actions, or the run in a replay.json")
    replay.add_argument("actions", help="a JSON file; `-` reads it from stdin")
    replay.add_argument("--seed", type=int, default=0)
    replay.add_argument("--film", type=Path, help="write a deeproot-film/1 file")
    replay.add_argument("--png", type=Path, help="write a picture of the last state")
    commands.add_parser("bench", help="measure steps a second")
    args = parser.parse_args(argv)
    if args.command is None:
        if args.port is None:
            parser.error("say what to do: replay, bench or --port")
        serve(args.port)
        return
    if args.command == "bench":
        print(bench())
        return
    text = sys.stdin.read() if args.actions == "-" else Path(args.actions).read_text(encoding="utf-8")
    try:
        data, seed = json.loads(text), args.seed
        if isinstance(data, dict):  # a replay from a task that graded a bot
            data, seed = data["meta"]["run"]["actions"], data["meta"]["run"]["seed"]
        game, recorder = play(seed, data)
    except (ValueError, KeyError, TypeError) as error:
        parser.error(f"bad actions: {error}")
    if args.film:
        write_film(recorder, args.film)
    if args.png:
        from deeproot.render import render_png

        args.png.write_bytes(render_png(game))
    print(json.dumps(game.observe() | {"blocks": None}))


if __name__ == "__main__":
    main()
