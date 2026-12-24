"""A game's own files, as a model may see them: to list, to search and to read, and no way to change anything.

What may be read is decided once, by walking the folder. A path is then only ever looked up in that list, so
`..`, an absolute path or a link leads nowhere. Links are left out, and so is what could hold a secret.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

# Beside everything whose name begins with a dot, such as .git, .env and .playtester.
NOT_THESE_FOLDERS = frozenset(
    "node_modules __pycache__ venv env dist build out target bin obj Library Temp Logs Binaries Intermediate "
    "DerivedDataCache Saved rollouts secrets".split()
)
SECRET_NAMES = (
    "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx", "*.ppk", "*.gpg", "*.asc",
    "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*", "credentials*", "secret.*", "secrets.*",
    "*service*account*.json", "*.token", "*.tfstate", "*.tfvars", "export_credentials*",
)  # fmt: skip
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"
    r"|\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|github_pat_\w{20,}|xox[abprs]-[\w-]{10,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,})"
    r"|(?<=://)[^\s/:@]+:[^\s/@]+(?=@)",
    re.DOTALL,
)
# `API_KEY = "..."`, whatever the language. Only a long value without spaces, so that code stays readable.
NAMED_SECRET = re.compile(
    r"""(?i)((?:api[_-]?key|secret|password|passwd|access[_-]?token|auth[_-]?token|private[_-]?key)\w*"""
    r"""["']?\s*[:=]\s*["'])([^\s"']{8,})(?=["'])"""
)
HIDDEN = "[hidden]"
MOST_FILES = 20_000
LARGEST = 2_000_000  # bytes. Beyond this, it is data and not code
MOST_LINES = 400
LONGEST_LINE = 400
MOST_CHARACTERS = 30_000
MOST_FOUND = 60
MOST_LISTED = 200


class NotReadable(Exception):
    """Says to the model why it does not get this."""


@dataclass(slots=True)
class GameFiles:
    root: Path
    paths: tuple[str, ...] = field(init=False)
    opened: set[str] = field(init=False, default_factory=set)

    def __post_init__(self) -> None:
        self.root = self.root.resolve()
        self.paths = tuple(sorted(self._walk()))

    def _walk(self) -> list[str]:
        found: list[str] = []
        for folder, folders, files in os.walk(self.root, followlinks=False):
            here = Path(folder)
            folders[:] = sorted(
                f for f in folders
                if not f.startswith(".") and f not in NOT_THESE_FOLDERS and not _is_link(here / f)
            )  # fmt: skip
            for name in files:
                path = here / name
                if name.startswith(".") or _may_be_secret(name) or _is_link(path) or not path.is_file():
                    continue
                found.append(path.relative_to(self.root).as_posix())
                if len(found) >= MOST_FILES:
                    return found
        return found

    def find(self, path: str) -> str | None:
        """The path as the list has it, or None."""
        wanted = path.strip().replace("\\", "/").removeprefix("./")
        return wanted if wanted in self.paths else None

    def text(self, path: str) -> str:
        """All of a file, without secrets."""
        known = self.find(path)
        if known is None:
            raise NotReadable(f"there is no file {path!r} that you may read. Use list_files")
        whole = self.root / known
        # The folder may have changed since it was walked.
        if whole.resolve() != whole:
            raise NotReadable(f"{known} is a link")
        try:
            if whole.stat().st_size > LARGEST:
                raise NotReadable(f"{known} is too large to read")
            data = whole.read_bytes()
        except OSError as error:
            raise NotReadable(f"{known} cannot be read: {error.strerror}") from None
        if b"\0" in data[:4096]:
            raise NotReadable(f"{known} is not a text")
        clean = SECRETS.sub(_hide, data.decode("utf-8", "replace"))
        return NAMED_SECRET.sub(rf"\1{HIDDEN}", clean)

    # The tools

    def read(self, path: str, first: int = 1, lines: int = MOST_LINES) -> str:
        text = self.text(path)
        self.opened.add(self.find(path) or path)
        all_lines = text.splitlines()
        first = max(1, first)
        shown: list[str] = []
        size = 0
        for number, line in enumerate(all_lines[first - 1 :][: max(1, min(lines, MOST_LINES))], first):
            shown.append(f"{number}\t{_short(line)}")
            size += len(shown[-1]) + 1
            if size > MOST_CHARACTERS:
                break
        last = first + len(shown) - 1
        if last < first:
            return f"{path} has {len(all_lines)} lines."
        return f"{path}, lines {first} to {last} of {len(all_lines)}:\n" + "\n".join(shown)

    def search(self, words: str, files: str = "") -> str:
        """Plain words, not a pattern: a pattern from outside could keep this machine busy for ever."""
        wanted = words.strip().lower()
        if not wanted:
            raise NotReadable("say what to search for")
        found: list[str] = []
        for path in self.paths:
            if files and not fnmatch.fnmatch(path, files) and not fnmatch.fnmatch(Path(path).name, files):
                continue
            try:
                text = self.text(path)
            except NotReadable:
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if wanted in line.lower():
                    found.append(f"{path}:{number}: {_short(line.strip(), 200)}")
                    if len(found) >= MOST_FOUND:
                        return "\n".join([*found, "There is more. Search for something narrower."])
        return "\n".join(found) or f"{words!r} does not stand in any file."

    def list(self, folder: str = "") -> str:
        """What lies in one folder. A folder in it comes with the number of its files."""
        inside = folder.strip().replace("\\", "/").removeprefix("./").strip("/")
        prefix = f"{inside}/" if inside not in ("", ".") else ""
        folders: dict[str, int] = {}
        files: list[str] = []
        for path in self.paths:
            if not path.startswith(prefix):
                continue
            name, slash, _ = path[len(prefix) :].partition("/")
            if slash:
                folders[name] = folders.get(name, 0) + 1
            else:
                files.append(name)
        if not files and not folders:
            raise NotReadable(f"there is no folder {folder!r} that you may read")
        lines = [f"{prefix}{name}/ ({count} files)" for name, count in folders.items()]
        lines += [f"{prefix}{name}" for name in files]
        more = [f"and {len(lines) - MOST_LISTED} more"] if len(lines) > MOST_LISTED else []
        return "\n".join(lines[:MOST_LISTED] + more)


def _is_link(path: Path) -> bool:
    """Also a junction of Windows, for which Python 3.11 has no question of its own."""
    return path.is_symlink() or path.resolve() != path


def _may_be_secret(name: str) -> bool:
    return any(fnmatch.fnmatch(name.lower(), pattern) for pattern in SECRET_NAMES)


def _hide(match: re.Match[str]) -> str:
    """Keeps the lines, so that line numbers stay right."""
    return HIDDEN + "\n" * match[0].count("\n")


def _short(line: str, longest: int = LONGEST_LINE) -> str:
    return line if len(line) <= longest else f"{line[:longest]}... ({len(line)} characters)"
