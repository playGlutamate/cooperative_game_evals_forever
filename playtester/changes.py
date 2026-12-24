"""Which version of a game was played: one short text for all the files that a playtest depends on.

    [[playtest]]
    game = "games/lamps"
    watch = ["games/lamps/level_1", "shared/*.js", "!*.md"]

Paths start at the folder of the plan. A folder stands for all that is in it, `*` for anything, `/` too, and
`!` leaves out. Without `watch`, it is the whole folder of the game. What git ignores is no part of a version,
unless `watch` names a folder that is ignored as a whole, such as a finished build.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from playtester.errors import PlaytesterError

WILD = frozenset("*?[")
NOT_THESE = frozenset(
    {"__pycache__", "node_modules"}
)  # and all that begins with a dot, where there is no git


def _listed(folder: Path) -> Iterator[Path]:
    """What git knows or would add. Without git, or in a folder that it ignores, all files."""
    words = ["git", "-C", str(folder), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    try:
        found = subprocess.run(words, capture_output=True, timeout=120)
        names = found.stdout.decode("utf-8", "surrogateescape").split("\0") if found.returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired):
        names = []
    paths = [folder / name for name in dict.fromkeys(names) if name]
    if paths:
        for path in paths:
            if path.is_dir() and not path.is_symlink():  # A repository in the repository.
                yield from _listed(path)
            elif path.is_symlink() or path.is_file():  # Not one that was deleted.
                yield path
        return
    for at, folders, files in os.walk(folder):
        folders[:] = [one for one in folders if not one.startswith(".") and one not in NOT_THESE]
        yield from (Path(at) / one for one in files if not one.startswith("."))


def _fits(path: Path, pattern: Path) -> bool:
    return path.is_relative_to(pattern) or fnmatchcase(path.as_posix(), pattern.as_posix())


def _absolute(folder: Path, words: str) -> Path:
    return Path(os.path.normpath(folder / words))


@dataclass(slots=True)
class Versions:
    """Reads each file once, however many playtests depend on it."""

    folder: Path
    """Of the plan."""
    _files: dict[Path, tuple[Path, ...]] = field(default_factory=dict)
    _hashes: dict[Path, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.folder = self.folder.resolve()

    def _hash(self, path: Path) -> str:
        if path not in self._hashes:
            data = os.readlink(path).encode() if path.is_symlink() else path.read_bytes()
            self._hashes[path] = hashlib.sha256(data).hexdigest()
        return self._hashes[path]

    def _of(self, words: str) -> list[Path]:
        pattern = _absolute(self.folder, words)
        base = pattern
        while WILD.intersection(str(base)) and not base.exists():
            base = base.parent
        if base.is_file():
            return [base]
        if base not in self._files:
            self._files[base] = tuple(_listed(base)) if base.is_dir() else ()
        return [path for path in self._files[base] if _fits(path, pattern)]

    def of(self, watch: Sequence[str], root: Path, without: Iterable[Path], words: Mapping[str, Any]) -> str:
        """`words` are the settings that a player notices, `without` are files that are never a part."""
        wanted = [one for one in watch if not one.startswith("!")] or [str(root.resolve())]
        out = [_absolute(self.folder, one[1:]) for one in watch if one.startswith("!")]
        # `!*.md` means those in every folder, also beside the plan's.
        anywhere = [one[1:] for one in watch if one.startswith("!") and "/" not in one]
        out += [one.resolve() for one in without]
        files: set[Path] = set()
        for one in wanted:
            found = self._of(one)
            if not found and watch:
                raise PlaytesterError(
                    f"watch: there is no file {one!r}.", "Paths start at the plan's folder."
                )
            files.update(found)
        kept = sorted(
            (os.path.relpath(path, self.folder).replace(os.sep, "/"), path)
            for path in files
            if not any(_fits(path, no) for no in out)
            and not any(fnmatchcase(path.name, no) for no in anywhere)
        )
        whole = hashlib.sha256(json.dumps(words, sort_keys=True, default=str).encode())
        for name, path in kept:
            whole.update(f"\n{self._hash(path)} {name}".encode("utf-8", "surrogateescape"))
        return whole.hexdigest()[:16]
