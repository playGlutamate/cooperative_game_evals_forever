"""Unreal 5: how a playtest starts a project, and what `doctor` looks at."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.checks import Need
    from playtester.settings import Settings

_EDITORS = {
    "linux": "Engine/Binaries/Linux/UnrealEditor",
    "darwin": "Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor",
    "win32": "Engine/Binaries/Win64/UnrealEditor.exe",
}
_USUAL_PLACES = {
    "linux": ("~", "~/UnrealEngine", "/opt", "/opt/unreal-engine", "/home/ue4/UnrealEngine"),
    "darwin": ("/Users/Shared/Epic Games",),
    "win32": (r"C:\Program Files\Epic Games", r"D:\Epic Games", r"C:\Epic Games"),
}
_FIX = "Set the variable UE_ROOT to Unreal's folder, the one that holds the folder `Engine`"
OPTIONS = (
    "-game",
    "-windowed",
    "-ResX=1280",
    "-ResY=720",
    "-ForceRes",
    "-nosplash",
    "-unattended",
    "-stdout",
)


def project(root: Path) -> Path | None:
    """The project's .uproject."""
    return next(iter(sorted(root.glob("*.uproject"))), None)


def name(root: Path) -> str | None:
    found = project(root)
    return found.stem if found else None


def editor(root: Path) -> Path | None:
    """Unreal's editor on this machine, which can also run a project as a game."""
    program = _EDITORS.get(sys.platform)
    if program is None:
        return None
    chosen = os.environ.get("UE_ROOT")
    if chosen:
        path = Path(chosen).expanduser() / program
        return path if path.is_file() else None
    wanted = _version(root)
    found = []
    for place in _USUAL_PLACES[sys.platform]:
        folder = Path(place).expanduser()
        found += [folder / program, *sorted(folder.glob(f"UE_*/{program}"), reverse=True)]
    there = [path for path in found if path.is_file()]
    return next((path for path in there if wanted and f"UE_{wanted}" in path.parts), next(iter(there), None))


def _version(root: Path) -> str:
    """The version of Unreal that the project names, such as 5.6, or nothing."""
    file = project(root)
    try:
        about = json.loads(file.read_text(encoding="utf-8-sig")) if file else {}
    except (OSError, ValueError):
        return ""
    return str(about.get("EngineAssociation", "")) if isinstance(about, dict) else ""


def start(settings: Settings) -> tuple[list[str], dict[str, str]]:
    root = settings.folder
    program, file = editor(root), project(root)
    if program is None:
        raise PlaytesterError("Unreal was not found on this machine.", _FIX)
    if file is None:
        raise PlaytesterError(f"There is no .uproject in {root}.", "Correct `folder` under [game]")
    return [str(program), str(file), *OPTIONS], {}


def needs(root: Path) -> list[Need]:
    from playtester.checks import Need

    program = editor(root)
    plugin = root / "Plugins/Playtester"
    built = any((plugin / "Binaries").glob("*/*Playtester*"))
    return [
        Need("Unreal", program is not None, str(program or ""), "" if program else _FIX),
        Need("The plugin in the game", (plugin / "Playtester.uplugin").is_file(), fix="playtester init"),
        Need(
            "The plugin is compiled",
            built,
            fix="Open the project in the editor once, and let it build the plugin",
            optional=True,
        ),
    ]
