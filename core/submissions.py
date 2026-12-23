"""What an agent handed in, as one file next to its record, so that anyone can grade it again.

One plain tar file, because Git would not keep a folder as it was: a `.gitattributes`, a `.gitignore` or a
`.git` in it would change line ends or leave files out. Nothing is compressed, so a search for private data
can look inside.
"""

from __future__ import annotations

import tarfile
from collections.abc import Iterator
from pathlib import Path

from core.containers import keep_plain_files
from core.errors import UsageError

SUBMISSION = "submission.tar"
# A larger one stays out of the repository. Today's tasks take a ROM of 512 kB or a small game.
MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 10_000


def _plain(entry: tarfile.TarInfo) -> tarfile.TarInfo:
    """The same files always give the same bytes, which say nothing about the person's machine."""
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = ""
    entry.mtime = 0
    entry.mode = 0o755 if entry.isdir() or entry.mode & 0o100 else 0o644
    return entry


def pack(folder: Path, target: Path) -> bool:
    """False, and no file, if it is too large to post."""
    found = sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix())
    if len(found) > MAX_FILES or sum(p.stat().st_size for p in found if p.is_file()) > MAX_BYTES:
        return False
    with tarfile.open(target, "w", format=tarfile.PAX_FORMAT) as tar:
        for path in found:
            tar.add(path, path.relative_to(folder).as_posix(), recursive=False, filter=_plain)
    return True


def _entries(tar: tarfile.TarFile) -> Iterator[tarfile.TarInfo]:
    """Anyone may have made this file, so its limits hold here too."""
    size = 0
    for number, entry in enumerate(tar, 1):
        size += entry.size
        if number > MAX_FILES or size > MAX_BYTES:
            raise UsageError(f"{SUBMISSION} holds more than {MAX_BYTES // 1024**2} MB or {MAX_FILES} files")
        yield entry


def unpack(source: Path, folder: Path) -> None:
    folder.mkdir()
    try:
        with tarfile.open(source, "r:") as tar:
            for entry in _entries(tar):
                if entry.isreg() or entry.isdir():
                    tar.extract(entry, folder, filter="data")
    except tarfile.TarError as error:
        raise UsageError(f"{source} cannot be unpacked: {error}") from error
    keep_plain_files(folder)


def contents(source: Path) -> Iterator[tuple[str, bytes]]:
    """The name and content of each file in it."""
    with tarfile.open(source, "r:") as tar:
        for entry in _entries(tar):
            file = tar.extractfile(entry) if entry.isreg() else None
            yield entry.name, file.read() if file else entry.linkname.encode(errors="replace")
