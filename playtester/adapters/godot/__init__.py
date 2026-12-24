"""Godot 4: what `init` changes in a project, how a playtest starts it, and what `doctor` looks at."""

from __future__ import annotations

import os
import re
import sys
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.adapters.godot import engine, image

if TYPE_CHECKING:
    from playtester.checks import Need
    from playtester.engines import Change
    from playtester.settings import Settings

OWN_SCREEN = True
AUTOLOAD = 'Playtester="*res://addons/playtester/playtester.gd"'


def changes(root: Path) -> list[Change]:
    from playtester.engines import Change

    file = root / "project.godot"
    old = file.read_text(encoding="utf-8-sig")
    new = with_autoload(old)
    wanted = [] if new == old else [Change(file, new, "loads the add-on with the game")]
    helper = root / "addons/playtester/Playtester.cs"
    if engine.uses_csharp(root) and not helper.exists():
        text = (Path(__file__).parent / "Playtester.cs").read_text(encoding="utf-8")
        wanted.append(Change(helper, text, "lets C# code name its actions"))
    return wanted


def with_autoload(text: str) -> str:
    """First in the list, so that it is there before the game's own autoloads need it."""
    if re.search(r'^Playtester\s*=\s*"', text, re.MULTILINE):
        return text
    section = re.search(r"^\[autoload\][ \t]*\r?\n(?:[ \t]*\r?\n)*", text, re.MULTILINE)
    if section:
        return text[: section.end()] + AUTOLOAD + "\n" + text[section.end() :]
    return text.rstrip() + f"\n\n[autoload]\n\n{AUTOLOAD}\n"


def start(settings: Settings) -> tuple[list[str], dict[str, str]]:
    # -P: a folder of the game that is called `playtester` must not take the place of this package.
    command = [sys.executable, "-P", "-m", "playtester.adapters.godot", str(settings.folder)]
    if settings.container.use != "none":
        # The container has this package already, and its Godot is one of `mounts` or in the image.
        return command + [word for path in settings.container.mounts for word in ("--godot", path)][-2:], {}
    package = str(Path(__file__).resolve().parents[3])
    return command, {"PYTHONPATH": os.pathsep.join(filter(None, [package, os.environ.get("PYTHONPATH")]))}


def contain(settings: Settings) -> Settings:
    """The person's own Godot, or where there is none, as on a build server, an image that has it."""
    box, root = settings.container, settings.folder
    # Godot writes into the project's folder .godot. It gets a copy, which is thrown away.
    box = replace(box, writable=True)
    if not box.image and not box.dockerfile:
        try:
            program = engine.find(root)
        except engine.GodotError:
            if engine.uses_csharp(root) or "GODOT" in os.environ:
                raise
            box = replace(box, dockerfile=str(image.write(settings.root, engine.wanted_version(root))))
        else:
            box = replace(box, mounts=(*box.mounts, program.path))
    return replace(settings, container=box)


def needs(root: Path) -> list[Need]:
    from playtester.checks import Need

    found = []
    try:
        program = engine.find(root)
        found.append(Need("Godot", ok=True, detail=f"{program.version} at {program.path}"))
    except engine.GodotError as error:
        found.append(Need("Godot", ok=False, detail=error.message, fix=error.fix))
    present = "Playtester=" in (root / "project.godot").read_text(encoding="utf-8-sig")
    present = present and (root / "addons/playtester/playtester.gd").is_file()
    found.append(Need("The add-on in the game", present, "", "" if present else "playtester init"))
    if sys.platform == "linux":
        screen = engine.has_xvfb() or engine.has_display()
        detail = "" if screen else "without it the agent gets text and no pictures"
        found.append(
            Need("A screen", screen, detail, "" if screen else "sudo apt install xvfb", optional=True)
        )
    return found


def name(root: Path) -> str | None:
    """What the maker calls the game."""
    found = re.search(r'^config/name="(.+)"', engine.project(root), re.MULTILINE)
    return found[1] if found else None
