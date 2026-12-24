"""The kinds of player: one text file each. Anybody can add their own beside the game, and name its path.

The first line is `# Name: what they are like`. A line `<!-- pictures: deuteranopia -->` changes the pictures
that this player gets; `protanopia` and `tritanopia` work too. The rest is told to the player word for word.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path

from playtester.agents.interface import UsageError
from playtester.agents.pictures import COLOUR_BLIND
from playtester.agents.record import label

HERE = Path(__file__).parent
DEFAULT = "first-timer"
PICTURES = re.compile(r"^<!--\s*pictures:\s*(\S+)\s*-->\s*$", re.MULTILINE)
ALSO = {"color-blind": "colour-blind", "colorblind": "colour-blind", "colourblind": "colour-blind"}
LONGEST = 20_000  # characters


@dataclass(frozen=True, slots=True)
class Persona:
    name: str
    title: str
    text: str
    blindness: str | None = None


def names() -> list[str]:
    return sorted(p.stem for p in HERE.glob("*.md"))


def read(path: Path) -> Persona:
    try:
        text = path.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read the player in {path}: {error}") from error
    if not text or len(text) > LONGEST:
        raise UsageError(f"{path} must hold a description of the player, of at most {LONGEST} characters")
    blindness = None
    if found := PICTURES.search(text):
        blindness = found.group(1).lower()
        if blindness not in COLOUR_BLIND:
            raise UsageError(f"{path}: `pictures` can be {', '.join(sorted(COLOUR_BLIND))}, not {blindness}")
        text = PICTURES.sub("", text)
    first, _, rest = text.partition("\n")
    title = first.removeprefix("#").strip() if first.startswith("#") else path.stem
    body = rest.strip() if first.startswith("#") else text
    return Persona(label(path.stem), title, body or title, blindness)


def find(name: str, root: Path = Path()) -> Persona:
    """One of ours by its name, or the maker's own by the path of a text file."""
    known = names()
    name = ALSO.get(name, name)
    if name in known:
        return read(HERE / f"{name}.md")
    path = root / name
    if path.suffix in (".md", ".txt") or path.is_file():
        return read(path)
    near = difflib.get_close_matches(name, known, n=1)
    hint = f"Did you mean {near[0]}?" if near else f"There are: {', '.join(known)}."
    raise UsageError(
        f"there is no kind of player called {name!r}. {hint}", "or give the path of a .md or .txt file"
    )
