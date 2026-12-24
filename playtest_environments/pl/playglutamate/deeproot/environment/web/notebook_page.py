"""A life on a strange island as a film, with a notebook beside it that fills up as the rules are found out.

The notebook holds what follows from the tries and from what the game said about them. What a bot thought is
not recorded, so the page does not claim to know it. The true rules stand beside the notes at the end.
`derived_tasks/strange_island/watch/page.py` makes these pages.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from attempt_page import WEB, build
from deeproot.blocks import FOOD
from deeproot.film import Recorder

PICKS = ("iron_pick", "stone_pick", "wood_pick")
type Json = dict[str, Any]


class Notes:
    """Writes down what a player can learn. Equal news come once."""

    def __init__(self, game: Any) -> None:
        self.game = game
        self.lines: list[Json] = []
        self._known: set[str] = set()
        self._dusk = False

    def _add(self, line: Json) -> None:
        key = json.dumps(line, sort_keys=True)
        # Every spoiled craft costs something, so all of them are told.
        if key not in self._known or line.get("lost"):
            self._known.add(key)
            self.lines.append({"step": self.game.step_count, **line})

    def look(self, action: Json, fed_before: int) -> None:
        """After every step."""
        game, args = self.game, action.get("args") or {}
        said, me = game.message, game.players[0]
        tier = next((3 - n for n, name in enumerate(PICKS) if name in me.inventory), 0)
        if action["name"] == "craft" and " spoiled: " in said:
            parts = said.split(" spoiled: ")[1].split(", ")
            self._add(
                {
                    "craft": args["item"],
                    "use": args["use"],
                    "no": [p.split()[0] for p in parts if p.endswith("has no place in it")],
                    "little": [p.split()[-1] for p in parts if p.startswith("too little")],
                    "missing": "something is missing" in parts,
                    "lost": True,
                }
            )
        elif action["name"] == "craft" and not said:
            self._add({"craft": args["item"], "use": args["use"]})
        elif said.endswith("your pick is too weak"):
            self._add({"weak": said.split(":")[0], "tier": tier})
        elif action["name"] == "eat" and (not said or said.endswith("made you ill")):
            fed = me.food - fed_before
            self._add(
                {"ate": args.get("item") or me.held, "fed": fed, "full": me.food == 20, "ill": bool(said)}
            )
        for event in game.events:
            if event["kind"] == "break" and event["block"] in game.rules.tiers:
                self._add({"cut": event["block"], "tier": tier})
            if event["kind"] == "dusk" and not self._dusk:
                self._dusk = True
                self._add({"dusk": round(game.day, 2)})


def film_of(game: Any, actions: Iterable[Json]) -> tuple[Json, list[Json]]:
    """Plays the actions on a fresh island. The film, and the notes."""
    recorder, notes = Recorder(game), Notes(game)
    for action in actions:
        fed = game.players[0].food
        game.step(action["name"], action.get("args"))
        recorder.frame()
        notes.look(action, fed)
    return recorder.film(), notes.lines


def ranges_of(ranges: Any) -> Json:
    """What each recipe could be, as the player knows it from the start: [least, most] of every material."""
    told: Json = {}
    for item, r in ranges.items():
        told[item] = {name: list(r.amount) for name in r.main}
        for name in r.also:
            low, high = told[item].get(name, r.extra)
            told[item][name] = [min(low, r.extra[0]), max(high, r.extra[1])]
    return told


def known_from_the_start(island: Any) -> Json:
    """What can differ, and by how much. `island` is the module with the ranges."""
    return {
        "ranges": ranges_of(island.RANGES),
        # One of these always goes in.
        "mains": {item: list(r.main) for item, r in island.RANGES.items()},
        "tiers": {name: list(tier) for name, tier in island.TIERS.items()},
        "feeds": list(island.FEEDS),
        "foods": list(FOOD),
    }


def page(
    film: Json, notes: list[Json], island: Any, rules: Any, record: Json, title: str, **more: Any
) -> str:
    """`island` is the module with the ranges, and `record` is as in a rollout: model, task and verdict."""
    told = known_from_the_start(island) | {"notes": notes, "truth": rules.to_json()}
    whole = build(film, record, title, **more)
    facts = json.dumps(told).replace("<", "\\u003c")
    style = f"<style>\n{(WEB / 'notebook.css').read_text(encoding='utf-8')}</style>\n</head>"
    script = (
        f'<script type="application/json" id="notebook-data">{facts}</script>\n'
        f"<script>\n{(WEB / 'notebook.js').read_text(encoding='utf-8')}</script>\n</body>"
    )
    head, _, rest = whole.partition("</head>")
    body, _, end = rest.rpartition("</body>")
    return f"{head}{style}{body}{script}{end}"
