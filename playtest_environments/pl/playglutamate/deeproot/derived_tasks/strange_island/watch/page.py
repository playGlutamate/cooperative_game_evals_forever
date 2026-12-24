"""A bot on a strange island, with a notebook beside the film: what can be known by now, and the truth.

`python page.py` shows our solution on island 4242. `python page.py --island 7 --bot <folder>` shows your bot.
It is also the page of an attempt, made from the folder of its rollout.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import webbrowser
from collections.abc import Iterator
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
sys.path[:0] = [str(TASK.parents[1] / "environment" / "web"), str(TASK / "task" / "shared")]

from attempt_page import read  # noqa: E402  (it puts the engine on the path)
from notebook_page import film_of, page  # noqa: E402

# isort: split
import island  # noqa: E402

NAME = "playglutamate/deeproot/strange_island"
SHOWN = 4242  # the world that all our films show. It was chosen before anybody had seen how this island ends


def load(folder: Path) -> Any:
    """The `Bot` of a folder. It runs here without a jail, so only use it for bots of your own."""
    before = sys.path[:], {name: sys.modules.pop(name, None) for name in ("bot", "skills")}
    sys.path.insert(0, str(folder.resolve()))
    try:
        return importlib.import_module("bot").Bot()
    finally:
        sys.path[:] = before[0]
        for name, module in before[1].items():
            sys.modules.pop(name, None)
            if module:
                sys.modules[name] = module


def chosen(game: Any, bot: Any) -> Iterator[dict[str, Any]]:
    while game.status == "playing":
        yield bot.act(json.loads(json.dumps(game.observe())))


def life(number: int, folder: Path) -> str:
    """The page of one open island, played now."""
    rules = island.rules_of(number)
    game = island.Island(number, rules)
    film, notes = film_of(game, chosen(game, load(folder)))
    ours = folder.resolve() == (TASK / "task/solution/bot").resolve()
    won = game.status == "won"
    end = "Won" if won else "Dead"
    summary = f"{end} at step {game.step_count}, with {len(game.milestones)} of 9 milestones"
    record = {
        "model": "Our own solution, a program" if ours else "A bot of your own",
        "task": NAME,
        "verdict": {"passed": won, "summary": f"{summary}. An open island, number {number}", "checks": []},
    }
    return page(film, notes, island, rules, record, f"Strange island {number}", open=True)


def page_of(folder: Path, note: str) -> str:
    record, run = read(folder)
    games = record["verdict"]["metrics"]["games"]
    shown = max(range(len(games)), key=lambda n: (games[n]["milestones"], -games[n]["steps"]))
    if games[shown]["steps"] != len(run["actions"]):
        raise ValueError("the recorded game is not the best one of the verdict")
    rules = island.rules_of(run["rules"])
    film, notes = film_of(island.Island(run["seed"], rules), run["actions"])
    if len(film["result"]["milestones"]) != games[shown]["milestones"]:
        raise ValueError("the recorded game does not end as the verdict says")
    return page(film, notes, island, rules, record, note, games=games, shown=shown)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--bot", type=Path, default=TASK / "task/solution/bot", help="a folder with bot.py")
    parser.add_argument("--island", type=int, default=SHOWN)
    parser.add_argument("--out", type=Path, default=Path("strange_island.local.html"))
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    args.out.write_text(life(args.island, args.bot), encoding="utf-8")
    print(f"wrote {args.out}")
    if not args.no_open:
        webbrowser.open(args.out.resolve().as_uri())


if __name__ == "__main__":
    main()
