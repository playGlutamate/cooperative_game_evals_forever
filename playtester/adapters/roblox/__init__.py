"""Finds a Roblox game that is kept in files with Rojo, and connects it.

A person starts the game, by Play in Roblox Studio. The address of the waiting tester gets there by a file in
a folder that Rojo watches: Rojo makes a module of it while it is there. An optional path of its own in
the project file would be tidier, but Rojo 7.6 does not notice when such a file appears later.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any

from playtester.checks import Need
from playtester.engines import Change

if TYPE_CHECKING:
    from playtester.settings import Settings

PROJECT = "default.project.json"
FOLDER = "Playtester"
CONNECT = "PlaytesterConnect.json"
SERVICE = "ServerScriptService"
ENTRY = f'"{FOLDER}": {{ "$path": "{FOLDER}" }}'
WORDS = (
    "Now press Play in Roblox Studio. Rojo must be connected: `rojo serve`, and Connect in Studio. "
    "Without Rojo, put this line into Studio's command bar first:\n"
    '  local m = game.ServerScriptService.Playtester.Playtester m:SetAttribute("Address", "{address}") '
    'm:SetAttribute("Token", "{token}")'
)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def _project(root: Path) -> dict[str, Any] | None:
    try:
        values = json.loads(_read(root / PROJECT))
    except ValueError:
        return None
    return values if isinstance(values, dict) and isinstance(values.get("tree"), dict) else None


def find(folder: Path) -> Path | None:
    """A Rojo project of a place. One without services is a library or a plugin."""
    file = folder / PROJECT
    if not file.is_file():
        return None
    values = _project(folder)
    text = _read(file)
    is_place = '"DataModel"' in text or f'"{SERVICE}"' in text or '"ReplicatedStorage"' in text
    return folder if is_place and (values is not None or '"tree"' in text) else None


def name(root: Path) -> str | None:
    values = _project(root)
    return str(values["name"]) if values and values.get("name") else None


def _entry(root: Path) -> object:
    values = _project(root)
    service = values["tree"].get(SERVICE) if values else None
    return service.get(FOLDER) if isinstance(service, dict) else None


def changes(root: Path) -> list[Change]:
    """Adds one entry to the project file, and leaves the rest of its text as it is."""
    values = _project(root)
    if values is None or _entry(root) is not None:
        return []
    tree = values["tree"]
    wanted = json.loads(json.dumps(values))
    wanted["tree"].setdefault(SERVICE, {})[FOLDER] = {"$path": FOLDER}
    text = _read(root / PROJECT)
    if SERVICE in tree:
        place, entry = rf'"{SERVICE}"\s*:\s*\{{', ENTRY
        rest = bool(tree[SERVICE])
    else:
        place, entry = r'"tree"\s*:\s*\{', f'"{SERVICE}": {{ {ENTRY} }}'
        rest = bool(tree)
    new = text
    if match := re.search(place, text):
        after = re.match(r"\s*", text[match.end() :])
        space = after[0] if after and "\n" in after[0] else " "
        new = text[: match.end()] + space + entry + ("," if rest else "") + text[match.end() :]
    try:
        right = json.loads(new) == wanted
    except ValueError:
        right = False
    if not right:
        new = json.dumps(wanted, indent=2, ensure_ascii=False) + "\n"
    return [Change(Path(PROJECT), new, "Rojo syncs the adapter into Studio")]


def steps(root: Path) -> list[str]:
    if _project(root) is not None:
        return []
    return [f"{PROJECT} cannot be read as plain JSON, so add this to its {SERVICE} yourself: {ENTRY}"]


def needs(root: Path) -> list[Need]:
    rojo = shutil.which("rojo")
    folder = root / FOLDER
    copied = (folder / "Playtester.luau").is_file() and (folder / "Playtest.server.luau").is_file()
    fix = f"add this to {SERVICE} in {PROJECT}: {ENTRY}"
    todo = "TODO" in _read(folder / "Playtest.server.luau")
    return [
        Need("Rojo", rojo is not None, rojo or "not on the PATH", "https://rojo.space", optional=True),
        Need("the adapter", copied, "" if not copied else str(folder), "playtester init"),
        Need("Rojo syncs the adapter", _entry(root) is not None or FOLDER in _read(root / PROJECT), "", fix),
        Need(
            "what the game is about",
            not todo,
            "still a TODO" if todo else "",
            f"write it in {FOLDER}/Playtest.server.luau",
            optional=True,
        ),
    ]


def by_hand(settings: Settings) -> tuple[list[Path], str]:
    """Only a person can start a Roblox game. Where the address goes, and what the person must do."""
    folder = settings.folder / FOLDER
    return ([folder / CONNECT] if folder.is_dir() else []), WORDS
