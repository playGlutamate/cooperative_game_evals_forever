"""Finds a Unity project, sets it up, and builds it with the Unity that is installed on this machine."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.checks import Need
from playtester.engines import Change
from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.settings import Settings

PACKAGE = "com.playglutamate.playtester"
BUILDS = Path(".playtester/build")
INPUT = "Playtester.Input"
OLDEST_INPUT_SYSTEM = (1, 3)
SOURCES = ("Assets", "Packages", "ProjectSettings")
BUILD_SECONDS = 3600
READS_INPUT = re.compile(r"(?<![\w.])Input\s*\.\s*(Get(Key|Axis|Button|Mouse)|mouse|anyKey|inputString)")
LOG_LINES = 40

# What Unity calls each kind of build, and the start of the arguments of the built game.
TARGETS = {
    "linux": ("StandaloneLinux64", "Game.x86_64"),
    "windows": ("StandaloneWindows64", "Game.exe"),
    "mac": ("StandaloneOSX", "Game.app"),
}
WINDOW = ["-screen-fullscreen", "0", "-screen-width", "1280", "-screen-height", "720", "-logFile", "-"]


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def name(root: Path) -> str | None:
    match = re.search(
        r"^\s*productName:\s*(.+?)\s*$", _read(root / "ProjectSettings/ProjectSettings.asset"), re.M
    )
    return match[1].strip("'\"") if match else None


def version(root: Path) -> str | None:
    match = re.search(r"m_EditorVersion:\s*(\S+)", _read(root / "ProjectSettings/ProjectVersion.txt"))
    return match[1] if match else None


def _old_input_system(root: Path) -> str | None:
    """The version of the Input System, if it is older than our part for it."""
    try:
        used = json.loads(_read(root / "Packages/manifest.json"))["dependencies"]["com.unity.inputsystem"]
    except (ValueError, KeyError, TypeError):
        return None
    match = re.match(r"(\d+)\.(\d+)", str(used))  # it may also be a path or an address
    return str(used) if match and (int(match[1]), int(match[2])) < OLDEST_INPUT_SYSTEM else None


def _scripts(folder: Path) -> Iterator[Path]:
    """The scripts of an assembly definition: those below it, without those of another one further down."""
    for path in sorted(folder.iterdir()):
        if path.is_dir() and not path.name.startswith(".") and not any(path.glob("*.asmdef")):
            yield from _scripts(path)
        elif path.suffix == ".cs":
            yield path


def changes(root: Path) -> list[Change]:
    """Scripts in an assembly definition see our `Input` only if it names our assembly."""
    result = []
    for file in sorted((root / "Assets").rglob("*.asmdef")):
        text = _read(file)
        try:
            values = json.loads(text)
        except ValueError:
            continue
        used = values.get("references") or []
        if INPUT in used or values.get("includePlatforms") == ["Editor"]:
            continue
        if not any(READS_INPUT.search(_read(script)) for script in _scripts(file.parent)):
            continue
        # The rest of the file stays as it is, so that the change is one line.
        entry = json.dumps(INPUT)
        match = re.search(r'"references"\s*:\s*\[(\s*)', text)
        if match:
            # keeps the shape of a list with one name on each line, and of one in a single line
            after = (f",{match[1]}" if match[1] else ", ") if used else ""
            new = text[: match.end()] + entry + after + text[match.end() :]
        else:
            line = "\n    " if "\n" in text.strip() else ""
            new = text.replace("{", f'{{{line}"references": [{entry}],{"" if line else " "}', 1)
        json.loads(new)
        result.append(Change(file, new, "the agent's keys reach the scripts of this assembly"))
    return result


def editor(root: Path) -> Path | None:
    """The Unity of the project's own version, where Unity Hub puts it. UNITY_EDITOR names another one."""
    given = os.environ.get("UNITY_EDITOR")
    if given:
        return Path(given) if Path(given).is_file() else None
    wanted = version(root)
    if wanted is None:
        return None
    if sys.platform == "win32":
        places = [Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Unity/Hub/Editor"]
        inside = "Editor/Unity.exe"
    elif sys.platform == "darwin":
        places, inside = [Path("/Applications/Unity/Hub/Editor")], "Unity.app/Contents/MacOS/Unity"
    else:
        places, inside = [Path.home() / "Unity/Hub/Editor", Path("/opt/unity/editors")], "Editor/Unity"
    return next((place / wanted / inside for place in places if (place / wanted / inside).is_file()), None)


def needs(root: Path) -> list[Need]:
    found, wanted = editor(root), version(root)
    fix = f"install Unity {wanted} with Unity Hub, or name the program in the variable UNITY_EDITOR"
    missing = [change.path.name for change in changes(root)]
    old = _old_input_system(root)
    update = "update Input System in the Package Manager. Until then the agent's keys do not reach it"
    return [
        *([Need("Input System 1.3 or newer", ok=False, detail=old, fix=update)] if old else []),
        Need(
            f"Unity {wanted or ''}".strip(), found is not None, str(found or ""), fix, optional=_built(root)
        ),
        Need("the package", (root / "Packages" / PACKAGE / "package.json").is_file(), "", "playtester init"),
        Need("scripts hear the agent's keys", not missing, ", ".join(missing), "playtester init"),
    ]


def _built(root: Path) -> bool:
    return any((root / BUILDS).glob("*/Game*"))


def _host() -> str:
    return {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")


def _newest(root: Path) -> float:
    newest = 0.0
    for source in SOURCES:
        for folder, _, files in os.walk(root / source):
            newest = max([newest, *(os.stat(os.path.join(folder, file)).st_mtime for file in files)])
    return newest


def _end(log: Path) -> str:
    """What went wrong. A compiler's errors say more than the last lines."""
    lines = _read(log).splitlines()
    errors = [
        line for line in lines if re.search(r"error CS\d+|playtester:|No valid Unity Editor license", line)
    ]
    return "\n".join(dict.fromkeys(errors[-LOG_LINES:] or lines[-LOG_LINES:]))


def build(root: Path, target: str) -> Path:
    """The built game, made again if a file of the project is newer."""
    kind, file = TARGETS[target]
    output = root / BUILDS / kind / file
    stamp = output.parent / "built"
    if stamp.is_file() and output.exists() and stamp.stat().st_mtime >= _newest(root):
        return output
    unity = editor(root)
    if unity is None:
        need = needs(root)[0]
        raise PlaytesterError(
            f"{need.name} is not installed here, and there is no new build to play",
            f"{need.fix}. Or build the game yourself and name it as `command` in playtester.toml",
        )
    if (root / "Temp/UnityLockfile").exists():
        raise PlaytesterError(
            "the project may be open in the Unity editor, and then it cannot be built",
            "close the editor (or delete Temp/UnityLockfile if it is closed). To play in the open editor: "
            "playtester play --listen, then the menu Playtester > Connect and Play",
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    log = output.parent / "build.log"
    print(f"Building the game with Unity. The first time takes minutes. Its log: {log}", file=sys.stderr)
    # Taken before the build, so that a change during it is not missed.
    newest = _newest(root)
    command = [str(unity), "-batchmode", "-nographics", "-quit", "-projectPath", str(root)]
    command += ["-executeMethod", "Playtester.PlaytestBuild.FromCommandLine", "-playtesterTarget", target]
    command += ["-playtesterOutput", str(output), "-logFile", str(log)]
    try:
        code = subprocess.run(command, stdin=subprocess.DEVNULL, timeout=BUILD_SECONDS).returncode
    except subprocess.TimeoutExpired as error:
        raise PlaytesterError(
            f"Unity did not finish in {BUILD_SECONDS // 60} minutes", f"read {log}"
        ) from error
    if code != 0 or not output.exists():
        raise PlaytesterError(
            f"Unity could not build the game (exit code {code}):\n{_end(log)}", f"read {log}"
        )
    stamp.touch()
    # Unity itself writes into the project while it builds. That is no change of the game.
    os.utime(stamp, (max(newest, _newest(root)),) * 2)
    return output


def start(settings: Settings) -> tuple[list[str], dict[str, str]]:
    """Builds the game if needed, and starts it. Used when playtester.toml names no command."""
    root = settings.folder
    target = "linux" if settings.container.use != "none" else _host()
    output = build(root, target)
    if target == "mac":
        inside = sorted((output / "Contents/MacOS").iterdir())
        output = inside[0]
    # Relative, so that the same command works where the folder is mounted in a container.
    return [f"./{output.relative_to(root).as_posix()}", *WINDOW], {}
