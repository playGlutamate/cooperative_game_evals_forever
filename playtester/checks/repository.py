"""What `playtester init` wrote, and whether it is still as it should be."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from playtester import initialise
from playtester.checks import Need, Place
from playtester.engines import Engine, choose, engines
from playtester.errors import PlaytesterError

TITLE = "Your game's folder"
ORDER = 20
FEW = 3


def _some(paths: list[Path], root: Path) -> str:
    names = [path.relative_to(root).as_posix() for path in paths]
    more = len(names) - FEW
    return ", ".join(names[:FEW]) + (f" and {more} more" if more > 0 else "")


def _adapter(engine: Engine, root: Path) -> list[Need]:
    steps, kept = initialise.adapter(engine, root, replace=False)
    name = f"Adapter for {engine.title}"
    if steps:
        detail = f"not in place: {_some([step.path for step in steps], root)}"
        return [Need(name, ok=False, detail=detail, fix="playtester init")]
    if kept:
        detail = f"differs from this version's: {_some(kept, root)}"
        fix = "if you did not change it yourself: playtester init --replace"
        return [Need(name, ok=False, detail=detail, fix=fix, optional=True)]
    return [Need(name, ok=True)]


def needs(place: Place) -> list[Need]:
    if place.settings is None:
        return [Need("playtester.toml", ok=False, detail=place.problem, fix=place.fix)]
    root = place.settings.root
    found = [Need("playtester.toml", ok=True, detail=str(root / initialise.SETTINGS))]
    name = place.settings.game.engine
    if not name or place.settings.game.how == "screen":
        return found
    try:
        engine = choose(name, engines())[0]
    except PlaytesterError:
        return found  # Any engine may be named that speaks the protocol by itself.
    found += _adapter(engine, root)
    more = engine.function("needs")
    # A finished build does not need what builds it, and a container brings what the game needs.
    own = bool(place.settings.game.command) or place.settings.container.use != "none"
    asked = more(root) if more is not None else ()
    return [*found, *(replace(need, optional=need.optional or own) for need in asked)]
