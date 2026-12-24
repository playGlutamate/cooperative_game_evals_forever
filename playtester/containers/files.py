"""Takes files out of a container and puts files into one, without trusting what is in there."""

from __future__ import annotations

import os
import stat
import subprocess
import tarfile
import threading
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import IO

from playtester.containers.errors import ContainerError

MOST_BYTES = 256 * 1024 * 1024
MOST_FILES = 20_000
MOST_DEPTH = 64
# Never needed to play, often large, and sometimes private.
LEFT_OUT = frozenset({".git", ".hg", ".svn", ".playtester"})


class TooMuchError(Exception):
    """More files or bytes than anybody would hand in."""


def _safe_parts(name: str) -> tuple[str, ...] | None:
    path = PurePosixPath(name)
    parts = tuple(p for p in path.parts if p != ".")
    # A backslash or a colon is an ordinary letter in Linux, but leads elsewhere on Windows.
    if path.is_absolute() or ".." in parts or any(c in p for p in parts for c in "\\:\0"):
        return None
    return parts


def unpack(stream: IO[bytes], target: Path, *, most_bytes: int, most_files: int = MOST_FILES) -> bool:
    """Write the ordinary files and folders of a tar stream to `target`, but no links and no devices.

    The first name in the stream becomes `target` itself. False if there was no file or folder to take.
    """
    count, total, found = 0, 0, False
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            count += 1
            total += member.size
            if count > most_files or total > most_bytes:
                raise TooMuchError(f"more than {most_files} files or {most_bytes // 1024**2} MB")
            parts = _safe_parts(member.name)
            if parts is None or len(parts) > MOST_DEPTH or not (member.isreg() or member.isdir()):
                continue
            place = target.joinpath(*parts[1:])
            if member.isdir():
                place.mkdir(parents=True, exist_ok=True)
            else:
                place.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                assert source is not None
                with place.open("wb") as file:
                    while data := source.read(1024 * 1024):
                        file.write(data)
                place.chmod(0o755 if member.mode & 0o100 else 0o644)
            found = True
    return found


def copy_out(command: Sequence[str], target: Path, *, most_bytes: int, seconds: float) -> bool:
    """Run a command that prints a tar stream, such as `docker cp name:path -`, and unpack it."""
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    assert process.stdout is not None
    clock = threading.Timer(seconds, process.kill)
    clock.start()
    try:
        return unpack(process.stdout, target, most_bytes=most_bytes)
    except (tarfile.TarError, EOFError, FileExistsError, IsADirectoryError, NotADirectoryError):
        # Nothing at all came, the stream was cut, or two names are the same on this machine.
        return False
    finally:
        clock.cancel()
        process.kill()
        process.stdout.close()
        process.wait()


def everybody_can_read(folder: Path) -> bool:
    """The game runs as an ordinary user in the container, so files that are only yours stay closed to it."""
    if os.name == "nt":
        return True
    for where, folders, files in os.walk(folder):
        if not os.stat(where).st_mode & stat.S_IROTH or not os.stat(where).st_mode & stat.S_IXOTH:
            return False
        folders[:] = [f for f in folders if f not in LEFT_OUT]
        for name in files:
            info = os.lstat(os.path.join(where, name))
            if stat.S_ISREG(info.st_mode) and not info.st_mode & stat.S_IROTH:
                return False
    return True


def pack(folder: Path, name: str, owner: int) -> Callable[[IO[bytes]], None]:
    """A function that writes `folder` as a tar stream, in which everybody may read and `owner` may write."""

    def readable(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        if PurePosixPath(info.name).name in LEFT_OUT:
            return None
        info.uid = info.gid = owner
        info.uname = info.gname = ""
        info.mode |= 0o755 if info.isdir() or info.mode & 0o100 or os.name == "nt" else 0o644
        return info

    def write(stream: IO[bytes]) -> None:
        with tarfile.open(fileobj=stream, mode="w|") as archive:
            archive.add(folder, arcname=name, filter=readable)

    return write


def copy_in(command: Sequence[str], write: Callable[[IO[bytes]], None], seconds: float) -> None:
    """Run a command that reads a tar stream, such as `docker cp - name:/`."""
    process = subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
    )
    assert process.stdin is not None and process.stderr is not None
    clock = threading.Timer(seconds, process.kill)
    clock.start()
    try:
        try:
            write(process.stdin)
            process.stdin.close()
        except OSError:
            # The command says why, just below.
            pass
        said = process.stderr.read().decode(errors="replace").strip()
        if process.wait() != 0:
            raise ContainerError(f"the files could not be copied into the container: {said[-1000:]}")
    finally:
        clock.cancel()
        process.kill()
        process.wait()
