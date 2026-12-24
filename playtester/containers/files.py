"""Takes files out of a container and puts files into one, without trusting what is in there."""

from __future__ import annotations

import os
import shutil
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
CHUNK = 1024 * 1024
# Never needed to play, often large, and sometimes private.
LEFT_OUT = frozenset({".git", ".hg", ".svn", ".playtester"})


class TooMuchError(Exception):
    """More files or bytes than anybody would hand in."""


def keep_plain_files(path: Path) -> bool:
    """Remove everything but ordinary files and folders. False when `path` itself had to go.

    A link that somebody handed in could lead to the grader's own reference answer.
    """
    waiting = [path]
    while waiting:
        item = waiting.pop()
        mode = item.lstat().st_mode
        if stat.S_ISDIR(mode):
            # A closed folder could hide a link from us, but not from a grader that runs as root.
            item.chmod(0o755)
            waiting += item.iterdir()
        elif stat.S_ISREG(mode):
            # Nor could we pass on a file that we cannot read.
            item.chmod(stat.S_IMODE(mode) | stat.S_IRUSR | stat.S_IWUSR)
        else:
            item.unlink()
    return path.exists()


def _parts(name: str) -> tuple[str, ...] | None:
    """The folders and the name, or None if this would lead out of the target."""
    path = PurePosixPath(name)
    parts = tuple(p for p in path.parts if p != ".")
    # A backslash or a colon is an ordinary letter in Linux, but leads elsewhere on Windows.
    if os.name == "nt" and any(c in p for p in parts for c in "\\:"):
        return None
    return None if path.is_absolute() or not parts or ".." in parts else parts


def unpack(stream: IO[bytes], target: Path, *, most_bytes: int, most_files: int | None = MOST_FILES) -> bool:
    """Write the ordinary files and folders of a tar stream to `target`, but no links and no devices.

    The first name in the stream becomes `target` itself. False if there was no file or folder to take. Modes
    and times stay, but for the setuid and setgid bits: an agent shall leave nobody a program that runs as
    root.
    """
    count, total, found = 0, 0, False
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            parts = _parts(member.name)
            count += 1
            total += member.size
            if most_files is not None and count > most_files:
                raise TooMuchError(f"more than {most_files} files")
            if total > most_bytes or len(parts or ()) > MOST_DEPTH:
                raise TooMuchError(
                    f"more than {most_bytes // 1024**2} MB or {MOST_DEPTH} folders in each other"
                )
            if parts is None:
                continue
            place = target.joinpath(*parts[1:])
            if member.isdir():
                place.mkdir(parents=True, exist_ok=True)
                place.chmod(0o755)
            elif member.isreg():
                place.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                assert source is not None
                with place.open("wb") as file:
                    shutil.copyfileobj(source, file, CHUNK)
                place.chmod(member.mode & 0o777 | 0o600)
                # A grader may build the work, and `make` goes by the times.
                os.utime(place, (member.mtime, member.mtime))
            elif member.islnk() and (first := _parts(member.linkname)) is not None:
                # A second name of a file that came before. Here too it takes no room of its own.
                whole = target.joinpath(*first[1:])
                if not whole.is_file():
                    continue
                place.parent.mkdir(parents=True, exist_ok=True)
                place.unlink(missing_ok=True)
                try:
                    os.link(whole, place)
                except OSError:  # not every disk knows second names
                    total += whole.stat().st_size
                    if total > most_bytes:
                        raise TooMuchError(f"more than {most_bytes // 1024**2} MB") from None
                    shutil.copy2(whole, place)
            else:
                continue
            found = True
    return found


def copy_out(
    command: Sequence[str],
    target: Path,
    *,
    most_bytes: int,
    seconds: float,
    most_files: int | None = MOST_FILES,
) -> bool:
    """Run a command that prints a tar stream, such as `docker cp name:path -`, and unpack it.

    All of it or nothing: False leaves no half of it behind, and neither does TooMuchError. Only a target that
    was there before keeps what it got.
    """
    process = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    assert process.stdout is not None
    clock = threading.Timer(seconds, process.kill)
    clock.start()
    whole, was_there = False, target.exists()
    try:
        found = unpack(process.stdout, target, most_bytes=most_bytes, most_files=most_files)
        while process.stdout.read(CHUNK):
            pass
        whole = process.wait() == 0 and found
    except (tarfile.TarError, EOFError, FileExistsError, IsADirectoryError, NotADirectoryError):
        # Nothing at all came, the stream was cut, or two names are the same on this machine.
        pass
    finally:
        clock.cancel()
        process.kill()
        process.stdout.close()
        process.wait()
        if not whole and not was_there:
            _remove(target)
    return whole


def _remove(target: Path) -> None:
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    else:
        target.unlink(missing_ok=True)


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
