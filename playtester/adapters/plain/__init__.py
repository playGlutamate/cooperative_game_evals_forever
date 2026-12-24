"""For a game that is an ordinary class in Python. It needs no adapter: see ../python/plain.py."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

SETTINGS = """\
[game]
name = "{name}"
engine = "plain"
# The class that an agent plays, as "module:name". Its public methods are the actions.
python = "OBJECT"
"""
GAME_WORDS = ("game", "world", "level", "puzzle", "match", "board", "dungeon", "arena")


def _classes(folder: Path) -> Iterator[tuple[int, str]]:
    """The classes that can be played, each with how much it looks like the game itself."""
    from playtester.adapters.python.plain import LOST, NO_ACTIONS, OVER, QUESTIONS, STATUSES, VIEWS, WON

    for file in sorted(folder.glob("*.py")):
        if file.name.startswith(("test_", "conftest", "setup.")) or not file.stem.isidentifier():
            continue
        try:
            tree = ast.parse(file.read_bytes())
        except (SyntaxError, ValueError):
            continue
        for kind in tree.body:
            if not isinstance(kind, ast.ClassDef) or kind.name.startswith("_"):
                continue
            methods = {one.name: one for one in kind.body if isinstance(one, ast.FunctionDef)}
            begin = methods.get("__init__")
            if begin and len(begin.args.args) - len(begin.args.defaults) > 1:
                continue
            named = {one.attr for one in ast.walk(kind) if isinstance(one, ast.Attribute)} | methods.keys()
            named |= {
                one.target.id
                for one in kind.body
                if isinstance(one, ast.AnnAssign) and isinstance(one.target, ast.Name)
            }
            acts = [name for name in methods if name not in NO_ACTIONS and not name.startswith(QUESTIONS)]
            shows = methods.keys() & {*VIEWS, "__str__"}
            ends = named & {*STATUSES, *WON, *LOST, *OVER, "winner"}
            sounds = any(word in kind.name.lower() for word in GAME_WORDS)
            if acts and shows and (ends or sounds):
                yield 2 * sounds + bool(ends) + ("reset" in methods), f"{file.stem}:{kind.name}"


def find(folder: Path) -> Path | None:
    return folder if any(_classes(folder)) else None


def settings(root: Path) -> str:
    found = sorted(_classes(root), key=lambda one: -one[0])
    return SETTINGS.replace("OBJECT", found[0][1] if found else "my_game:MyGame")
