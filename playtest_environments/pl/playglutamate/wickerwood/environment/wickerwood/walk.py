"""A recorded run as a film, `wickerwood-walk/1`: what the player saw before each pick, and at the end.

`{"schema", "views", "picks", "result"}`. `picks[i]` is the number of the option that leads from `views[i]` to
`views[i + 1]`. The views come from `web/view.py`, so neither the seed nor the order of the cards is in a
film.
"""

from __future__ import annotations

import gzip
import importlib.util
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from wickerwood.engine import Game

SCHEMA = "wickerwood-walk/1"
VIEW = Path(__file__).resolve().parent.parent / "web" / "view.py"


def _view() -> Callable[[Game], dict[str, Any]]:
    """`web/` is not a package, and `view` is too common a name to put on the path."""
    spec = importlib.util.spec_from_file_location("wickerwood_web_view", VIEW)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    view: Callable[[Game], dict[str, Any]] = module.view
    return view


def walk(positions: Iterable[Game], picks: list[int]) -> dict[str, Any]:
    view = _view()
    views = [view(game) for game in positions]
    if len(views) != len(picks) + 1:
        raise ValueError(f"{len(picks)} picks lead through {len(picks) + 1} positions, not {len(views)}")
    phase = views[-1]["phase"]
    result = phase if phase in ("won", "lost") else "playing"
    return {"schema": SCHEMA, "views": views, "picks": picks, "result": result}


def played(seed: int, picks: list[int]) -> dict[str, Any]:
    """The film of these picks in the wood of this seed."""
    game = Game(seed)
    positions = [game.copy()]
    for number in picks:
        game.pick(game.options()[number - 1])
        positions.append(game.copy())
    return walk(positions, picks)


def pack(film: dict[str, Any]) -> bytes:
    """Small, and the same bytes every time."""
    return gzip.compress(json.dumps(film, separators=(",", ":")).encode(), 9, mtime=0)


def film_of(replay: dict[str, Any]) -> bytes:
    """What `core.cli replay` calls with the JSON of a replay that a grader wrote."""
    states = [replay["initial_state"], *(step["state"] for step in replay["steps"])]
    picks = [step["action"]["args"]["number"] for step in replay["steps"]]
    return pack(walk(map(Game.from_json, states), picks))
