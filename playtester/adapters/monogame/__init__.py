"""Finds a MonoGame project, and says what `playtester init` writes into it.

A MonoGame game is often two projects: a small one that starts it, and a library with the game itself. The
adapter has to be in the one that reads the keyboard, because it takes the place of `Keyboard` there. The line
that changes is where the game is started.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.checks import Need
from playtester.engines import SKIPPED, Change
from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.settings import Settings

HERE = Path(__file__).parent
FOLDER = "Playtester"
OWN_FILES = ("MonoGamePlaytest.cs", "PlaytestInput.cs", "README.md")
SDK = "https://dotnet.microsoft.com/download"

FRAMEWORK = re.compile(r'"MonoGame\.Framework\.(DesktopGL|WindowsDX|DesktopVK|WindowsDX12|Native)"', re.I)
RUNS = re.compile(r"<OutputType>\s*(Win)?Exe\s*</OutputType>", re.IGNORECASE)
REFERENCE = re.compile(r'<ProjectReference\s+Include\s*=\s*"([^"]+)"')
TARGET = re.compile(r"<TargetFrameworks?>([^<]+)</TargetFrameworks?>")
READS_INPUT = re.compile(r"\b(?:Keyboard|Mouse|GamePad)\s*\.\s*GetState\s*\(")
# `game.Run();` for something made with `new` in the same file, or `new Game1().Run();`
START = re.compile(
    r"(?<![\w.])(?:(?P<game>\w+)|(?P<made>new\s+[\w.]+\s*\([^()]*\)))\s*\.\s*Run\s*\(\s*\)\s*;"
)
RUN = "Playtester.MonoGamePlaytest.Run"
DEEPEST = 4
FIX = f"Write {RUN}(game); in place of game.Run();"


@dataclass(frozen=True, slots=True)
class Layout:
    starts: Path  # the project file that makes the program
    reads: Path  # the project file whose code reads the input. Often the same


def _files(folder: Path, ending: str, depth: int = DEEPEST) -> Iterator[Path]:
    try:
        entries = sorted(os.scandir(folder), key=lambda entry: entry.name)
    except OSError:
        return
    for entry in entries:
        if entry.is_file() and entry.name.lower().endswith(ending):
            yield Path(entry.path)
    for entry in entries:
        hidden = entry.name.startswith(".") or entry.name in SKIPPED or entry.name == FOLDER
        if depth > 0 and not hidden and entry.is_dir(follow_symlinks=False):
            yield from _files(Path(entry.path), ending, depth - 1)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def _starts(project: Path) -> bool:
    text = _read(project)
    return bool(FRAMEWORK.search(text) and RUNS.search(text))


def _used_by(project: Path, root: Path) -> list[Path]:
    """The project and those that it refers to, inside the game's folder."""
    found = [project]
    for one in found:
        for name in REFERENCE.findall(_read(one)):
            path = Path(os.path.abspath(one.parent / name.replace("\\", "/")))
            if path not in found and path.is_file() and path.is_relative_to(root):
                found.append(path)
    return found


def layout(root: Path) -> Layout | None:
    """Which project starts the game and which one reads the input."""
    root = root.resolve()
    programs = [project for project in _files(root, ".csproj") if _starts(project)]
    # OpenGL runs everywhere, Windows' own graphics only there.
    programs.sort(key=lambda project: ("DesktopGL" not in _read(project), len(project.parts), str(project)))
    if not programs:
        return None
    starts = programs[0]

    def reads(project: Path) -> int:
        return sum(len(READS_INPUT.findall(_read(file))) for file in _files(project.parent, ".cs"))

    # max takes the first of equals, which is the program itself
    return Layout(starts, max(_used_by(starts, root), key=reads))


def find(folder: Path) -> Path | None:
    """A folder with a MonoGame program, or the folder of a solution that holds one."""
    names = [entry.name.lower() for entry in os.scandir(folder) if entry.is_file()]
    if any(name.endswith((".sln", ".slnx")) for name in names):
        return folder if layout(folder) else None
    projects = [folder / entry.name for entry in os.scandir(folder) if entry.name.lower().endswith(".csproj")]
    return folder if any(_starts(project) for project in projects) else None


def name(root: Path) -> str | None:
    """What the maker calls the game."""
    found = layout(root)
    if found is None:
        return None
    given = re.search(r"<(Product|AssemblyName)>([^<$]+)</", _read(found.starts))
    return given[2].strip() if given else found.starts.stem


def copies(root: Path) -> list[tuple[str, str]]:
    """The adapter goes into the project that reads the input."""
    found = layout(root)
    if found is None:
        return []
    target = Path(os.path.relpath(found.reads.parent, root.resolve())) / FOLDER
    shared = [f"../csharp/{file.name}" for file in sorted((HERE.parent / "csharp").glob("*.cs"))]
    return [(name, (target / Path(name).name).as_posix()) for name in (*OWN_FILES, *shared)]


def _start_line(project: Path) -> tuple[Path, str] | None:
    """The file that starts the game, with the changed text. None if that is not one plain `game.Run();`."""
    found = []
    for file in _files(project.parent, ".cs"):
        text = _read(file)
        for match in START.finditer(text):
            line = text[text.rfind("\n", 0, match.start()) + 1 : match.start()]
            made = match["made"] or re.search(rf"\b{re.escape(match['game'])}\s*=\s*new\b", text)
            if made and "//" not in line:
                changed = f"{RUN}({match['made'] or match['game']});"
                found.append((file, text[: match.start()] + changed + text[match.end() :]))
    return found[0] if len(found) == 1 else None


def changes(root: Path) -> list[Change]:
    found = layout(root)
    line = None if found is None else _start_line(found.starts)
    if line is None:
        return []
    why = "starts the game through the adapter. Without an agent it is the same as game.Run()"
    return [Change(line[0], line[1], why)]


def steps(root: Path) -> list[str]:
    """What the person must do because `changes` could not."""
    found = layout(root)
    if found is None or _is_connected(found.starts) or _start_line(found.starts):
        return []
    return [f"In {found.starts.parent.name}, find where the game is started. {FIX}"]


def _is_connected(project: Path) -> bool:
    return any("MonoGamePlaytest.Run(" in _read(file) for file in _files(project.parent, ".cs"))


def _dotnet() -> str | None:
    usual = Path.home() / ".dotnet" / ("dotnet.exe" if os.name == "nt" else "dotnet")
    return shutil.which("dotnet") or (str(usual) if usual.is_file() else None)


def _old_target(project: Path) -> str | None:
    """The adapter needs `global using`, which came with C# 10 and .NET 6."""
    match = TARGET.search(_read(project))
    names = match[1].split(";") if match else []
    old = [name for name in names if re.match(r"net4|netcoreapp|netstandard|net5\.", name.strip())]
    return old[0] if old and "<LangVersion>" not in _read(project) else None


def needs(root: Path) -> list[Need]:
    dotnet = _dotnet()
    found = layout(root)
    list_ = [
        Need(".NET SDK", dotnet is not None, dotnet or "", f"install it from {SDK}"),
        Need(
            "a MonoGame project",
            found is not None,
            "" if found is None else str(found.starts.name),
            "playtester.toml must be in the folder of the game's .csproj or .sln",
        ),
    ]
    if found is None:
        return list_
    folder = found.reads.parent / FOLDER
    copied = (folder / "MonoGamePlaytest.cs").is_file() and (folder / "PlaytestInput.cs").is_file()
    list_.append(Need("the adapter", copied, str(folder) if copied else "", "playtester init"))
    list_.append(Need("the game starts through the adapter", _is_connected(found.starts), "", FIX))
    old = _old_target(found.reads)
    if old:
        fix = f"add <LangVersion>10</LangVersion> to {found.reads.name}, or move to .NET 8"
        list_.append(Need("C# 10 or newer", ok=False, detail=f"{found.reads.name} is for {old}", fix=fix))
    return list_


def start(settings: Settings) -> tuple[list[str], dict[str, str]]:
    """Builds and starts the project. Used when playtester.toml names no command."""
    dotnet = _dotnet()
    if dotnet is None:
        raise PlaytesterError("the .NET SDK is not installed", f"install it from {SDK}")
    found = layout(settings.folder)
    if found is None:
        raise PlaytesterError(
            f"there is no MonoGame project in {settings.folder}",
            "move playtester.toml to the folder of the .csproj or .sln, or name the game's `command` in it",
        )
    # A game made for .NET 8 also runs on .NET 10, if that is what the machine has.
    quiet = {"DOTNET_NOLOGO": "1", "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_ROLL_FORWARD": "Major"}
    return [dotnet, "run", "--project", str(found.starts)], quiet
