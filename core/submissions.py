"""What an agent handed in, as one file next to its record, so that anyone can grade it again.

One plain tar file, because Git would not keep a folder as it was: a `.gitattributes`, a `.gitignore` or a
`.git` in it would change line ends or leave files out. Nothing is compressed, so a search for private data
can look inside.
"""

from __future__ import annotations

import io
import tarfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from core.errors import UsageError
from playtester.containers.files import keep_plain_files

SUBMISSION = "submission.tar"
# Stands next to the record instead, so that nobody can leave the other one out without saying so.
TOO_LARGE = "submission_too_large.txt"
# A larger one stays out of the repository. Today's tasks take a ROM of 512 kB or a small game.
MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 10_000


type Item = tuple[str, bool, bytes | None]  # name, whether it is a program, content or None for a folder


def _tar(items: Iterable[Item]) -> bytes:
    """The same files always give the same bytes, which say nothing about the person's machine."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, runs, data in sorted(items, key=lambda item: item[0]):
            entry = tarfile.TarInfo(name)
            entry.type = tarfile.DIRTYPE if data is None else tarfile.REGTYPE
            entry.mode = 0o755 if runs or data is None else 0o644
            entry.size = len(data or b"")
            tar.addfile(entry, io.BytesIO(data or b""))
    return out.getvalue()


def pack(folder: Path, target: Path) -> bool:
    """False, and only a note, if it is too large to post."""
    found = [p for p in folder.rglob("*") if p.is_file() or p.is_dir()]
    size = sum(p.stat().st_size for p in found if p.is_file())
    if len(found) > MAX_FILES or size > MAX_BYTES:
        note = (
            f"The agent handed in {len(found)} files and folders, {size} bytes. That is too much to post.\n"
        )
        target.with_name(TOO_LARGE).write_text(note, encoding="utf-8")
        return False
    items: list[Item] = [
        (
            p.relative_to(folder).as_posix(),
            bool(p.stat().st_mode & 0o100),
            None if p.is_dir() else p.read_bytes(),
        )
        for p in found
    ]
    target.write_bytes(_tar(items))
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
    """Raises UsageError for a file that no `pack` can have made, or that does not fit on this machine."""
    folder.mkdir()
    try:
        with tarfile.open(source, "r:") as tar:
            for entry in _entries(tar):
                if entry.isreg() or entry.isdir():
                    tar.extract(entry, folder, filter="data")
    except (tarfile.TarError, OSError, ValueError) as error:
        raise UsageError(f"{source} cannot be unpacked: {error}") from error
    keep_plain_files(folder)


def is_as_packed(source: Path) -> bool:
    """Whether packing its files again gives the same bytes. If not, somebody hid something between them."""
    items: list[Item] = []
    with tarfile.open(source, "r:") as tar:
        for entry in _entries(tar):
            if not (entry.isreg() or entry.isdir()):
                return False
            file = tar.extractfile(entry) if entry.isreg() else None
            items.append((entry.name, bool(entry.mode & 0o100), file.read() if file else None))
    return _tar(items) == source.read_bytes()


def contents(source: Path) -> Iterator[tuple[str, bytes]]:
    """The name and content of each file in it."""
    with tarfile.open(source, "r:") as tar:
        for entry in _entries(tar):
            file = tar.extractfile(entry) if entry.isreg() else None
            yield entry.name, file.read() if file else entry.linkname.encode(errors="replace")
