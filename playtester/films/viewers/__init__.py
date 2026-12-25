"""The kinds of viewer: one text file each, written like the players in `agents/personas/`.

They are tastes given to one model, not people. Anybody can write their own and name its path.
"""

from __future__ import annotations

from pathlib import Path

from playtester.agents import personas
from playtester.agents.interface import UsageError
from playtester.agents.personas import Persona

HERE = Path(__file__).parent


def names() -> list[str]:
    return sorted(p.stem for p in HERE.glob("*.md"))


def find(name: str, root: Path = Path()) -> Persona:
    """One of ours by its name, or the caller's own by the path of a text file."""
    if name in names():
        return personas.read(HERE / f"{name}.md")
    path = root / name
    if path.suffix in (".md", ".txt") or path.is_file():
        return personas.read(path)
    raise UsageError(
        f"there is no viewer called {name!r}. There are: {', '.join(names())}",
        "or give the path of a .md or .txt file",
    )


def panel(chosen: tuple[str, ...] = (), root: Path = Path()) -> tuple[Persona, ...]:
    """All of ours, if nobody is named."""
    found = tuple(find(name, root) for name in chosen or names())
    called = [viewer.name for viewer in found]
    if twice := sorted({name for name in called if called.count(name) > 1}):
        raise UsageError(f"two viewers are called {', '.join(twice)}", "name each one once")
    return found
