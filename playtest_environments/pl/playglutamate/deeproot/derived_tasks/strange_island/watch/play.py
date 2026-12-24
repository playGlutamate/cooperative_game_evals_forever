"""Play a strange island yourself: `python play.py`, or `python -m core.cli play strange_island`.

The book is wrong here. You choose what goes into everything, and a notebook beside the game keeps what
follows from your tries. The page never gets the true rules before the game is over.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
WEB = TASK.parents[1] / "environment" / "web"
sys.path[:0] = [str(p) for p in (WEB, TASK / "task" / "shared") if str(p) not in sys.path]

import live  # noqa: E402  (it puts the engine on the path)

# isort: split
import island  # noqa: E402
import notebook_page  # noqa: E402
from film_page import build_live_page  # noqa: E402


class IslandSession(live.Session):
    """The seed of the world is also the number of its rules."""

    def __init__(self, seed: int) -> None:
        super().__init__(seed)
        self.can_pair = False  # the bot beside you goes by the book

    def new_game(self, seed: int, players: int) -> island.Island:
        game = island.Island(seed, island.rules_of(seed))
        self.notes = notebook_page.Notes(game)
        return game

    def _meal(self) -> str:
        """What the button Eat takes: what is known to feed best, or else something that nobody has tried."""
        fed = {n["ate"]: 0 if n["ill"] else max(1, n["fed"]) for n in self.notes.lines if "ate" in n}
        carried = [name for name in live.FOOD if name in self.game.players[0].inventory]
        good = sorted((name for name in carried if fed.get(name)), key=lambda name: -fed[name])
        unknown = [name for name in carried if name not in fed]
        if carried and not good + unknown:
            raise ValueError("You carry only what makes you ill")
        return [*good, *unknown, "berry"][0]

    def step(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "eat" and "item" not in args:
            args = {"item": self._meal()}
        fed = self.game.players[0].food
        frame = super().step(name, args)
        self.notes.look({"name": name, "args": args}, fed)
        # The page tells of a spoiled craft in its own words, from the notes.
        self.message = "" if " spoiled: " in self.message else self.message.replace("_", " ")
        return frame

    def recipes(self) -> list[dict[str, Any]]:
        """Everything but what goes into it."""
        return [recipe | {"needs": [], "ready": False} for recipe in super().recipes()]

    def news(self) -> dict[str, Any]:
        over = self.game.status != "playing"
        truth = {"truth": self.game.rules.to_json()} if over else {}
        return super().news() | {"notes": self.notes.lines} | truth

    def everything(self) -> dict[str, Any]:
        return super().everything() | {
            "island": notebook_page.known_from_the_start(island),
            "can_pair": False,
        }

    def page(self) -> str:
        """The page of the normal game, with the notebook and the workbench of `island.js`."""
        script, style = (
            "\n".join((WEB / f"{name}.{kind}").read_text(encoding="utf-8") for name in ("notebook", "island"))
            for kind in ("js", "css")
        )
        start = f"<script>\n{(WEB / 'src' / 'start.js').read_text(encoding='utf-8')}"
        page = build_live_page()
        if page.count(start) != 1:
            raise ValueError("the page of the game has no place for the island")
        page = page.replace(start, f"<script>\n{script}</script>\n{start}")
        return page.replace("</head>", f"<style>\n{style}</style>\n</head>", 1)

    def film_page(self) -> bytes:
        """With the notebook and the true rules, but only when nothing can be given away any more."""
        if self.game.status == "playing":
            return super().film_page()
        won, reached = self.game.status == "won", len(self.game.milestones)
        end = f"{'Won' if won else 'Dead'} at step {self.game.step_count}, with {reached} of 9 milestones"
        record = {
            "model": "Played by hand",
            "task": "playglutamate/deeproot/strange_island",
            "verdict": {"passed": won, "summary": f"{end}. Island {self.game.seed}", "checks": []},
        }
        film = json.loads(json.dumps(self.recorder.film()))
        title = f"Strange island {self.game.seed}"
        page = notebook_page.page(film, self.notes.lines, island, self.game.rules, record, title, open=True)
        return page.encode()


def make_server(port: int, seed: int | None = None) -> live.LiveServer:
    return live.LiveServer(port, IslandSession(random.randrange(live.SEEDS) if seed is None else seed))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--port", type=int, default=live.DEFAULT_PORT)
    parser.add_argument("--seed", type=int, help="the number of the island. Default: any")
    args = parser.parse_args()
    live.run(lambda: make_server(args.port, args.seed), args.port)


if __name__ == "__main__":
    main()
