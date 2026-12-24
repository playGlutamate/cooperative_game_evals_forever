"""Finds Godot on this machine, and knows what a project asks of it."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from playtester.errors import PlaytesterError

NAMES = ("godot4", "godot", "Godot", "godot-mono", "godot4-mono", "godot-4")
DOWNLOAD = "install Godot 4 from https://godotengine.org/download, or set the variable GODOT to the program"


class GodotError(PlaytesterError):
    """Godot is missing, or it is not the one that the project needs."""


@dataclass(frozen=True, slots=True)
class Program:
    path: str
    version: str

    @property
    def number(self) -> tuple[int, int]:
        major, minor = re.findall(r"\d+", self.version)[:2]
        return int(major), int(minor)

    @property
    def csharp(self) -> bool:
        return ".mono." in self.version


def uses_csharp(root: Path) -> bool:
    return any(root.glob("*.csproj")) or bool(re.search(r'^config/features=.*"C#"', _project(root), re.M))


def wanted_version(root: Path) -> tuple[int, int] | None:
    """The version that the project was last saved with."""
    found = re.search(r'^config/features=.*?"(4)\.(\d+)"', _project(root), re.MULTILINE)
    return (int(found[1]), int(found[2])) if found else None


def _project(root: Path) -> str:
    try:
        return (root / "project.godot").read_text(encoding="utf-8-sig", errors="replace")
    except OSError as error:
        raise GodotError(f"there is no project.godot in {root}", "run this in the game's folder") from error


def _places() -> Iterator[str]:
    for name in NAMES:
        found = shutil.which(name)
        if found:
            yield found
    home = Path.home()
    if sys.platform == "darwin":
        for folder in (Path("/Applications"), home / "Applications"):
            for app in sorted(folder.glob("Godot*.app"), reverse=True):
                yield str(app / "Contents/MacOS/Godot")
    elif sys.platform == "win32":
        folders = [home / "Downloads", home / "Desktop", home / "scoop/apps/godot/current"]
        for variable in ("ProgramFiles", "LOCALAPPDATA"):
            if variable in os.environ:
                base = Path(os.environ[variable])
                folders += [base / "Godot", base / "Programs/Godot"]
                folders += sorted(base.glob("Microsoft/WinGet/Packages/GodotEngine*"))
        for folder in folders:
            yield from map(str, sorted(folder.glob("Godot_v4*.exe"), reverse=True))
            yield from map(str, sorted(folder.glob("Godot_v4*/Godot_v4*.exe"), reverse=True))
    else:
        for folder in (
            home / "Downloads",
            home / "Applications",
            home / ".local/bin",
            home,
            Path("/opt/godot"),
        ):
            yield from map(str, sorted(folder.glob("Godot_v4*linux*64"), reverse=True))
            yield from map(str, sorted(folder.glob("Godot_v4*/Godot_v4*linux*64"), reverse=True))
        yield str(home / ".steam/steam/steamapps/common/Godot Engine/godot.x11.opt.tools.64")


def version_of(path: str) -> str | None:
    """None if it is no Godot. It answers without opening a window."""
    try:
        done = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = [line for line in done.stdout.splitlines() if re.match(r"\d+\.\d+", line)]
    return lines[-1].strip() if lines else None


def find(root: Path) -> Program:
    """The Godot for this project: the one in the variable GODOT, or else the best that is installed."""
    csharp, wanted = uses_csharp(root), wanted_version(root)
    chosen = os.environ.get("GODOT")
    if chosen:
        path = shutil.which(chosen) or chosen
        version = version_of(path)
        if version is None:
            raise GodotError(f"the variable GODOT is {chosen}, and that does not start", DOWNLOAD)
        # The person said which one, so an older one than the project asks for is their choice.
        return _checked(Program(path, version), csharp=csharp, wanted=None)

    programs: list[Program] = []
    for path in dict.fromkeys(os.path.realpath(place) for place in _places() if Path(place).is_file()):
        version = version_of(path)
        if version:
            programs.append(Program(path, version))
    if not programs:
        raise GodotError("Godot was not found", DOWNLOAD)

    def fits(program: Program) -> tuple[bool, bool, bool, tuple[int, int]]:
        new_enough = wanted is None or program.number >= wanted
        return program.csharp or not csharp, new_enough, program.number == wanted, program.number

    return _checked(max(programs, key=fits), csharp=csharp, wanted=wanted)


def _checked(program: Program, *, csharp: bool, wanted: tuple[int, int] | None) -> Program:
    if program.number[0] != 4:
        raise GodotError(f"{program.path} is Godot {program.version}, and the add-on needs Godot 4", DOWNLOAD)
    if csharp and not program.csharp:
        raise GodotError(
            f"the game uses C#, and {program.path} is the Godot without .NET",
            "install the .NET version from https://godotengine.org/download, and set GODOT to it",
        )
    if wanted and program.number < wanted:
        major, minor = wanted
        raise GodotError(
            f"the game was made with Godot {major}.{minor}, and {program.path} is {program.version}",
            f"install Godot {major}.{minor} or later, or set the variable GODOT to it",
        )
    return program


def has_xvfb() -> bool:
    return shutil.which("Xvfb") is not None


def has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
