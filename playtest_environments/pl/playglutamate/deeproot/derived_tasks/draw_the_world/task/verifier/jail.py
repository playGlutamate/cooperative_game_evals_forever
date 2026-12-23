"""Runs submitted painters as a throwaway user inside /jail, without the hidden cameras and the rule.

The same way of keeping code apart as in `build_the_bot`, for programs that answer with pictures.
"""

from __future__ import annotations

import os
import random
import resource
import select
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path
from types import TracebackType
from typing import IO, Self

JAIL = Path("/jail")
HOME = JAIL / "painter"
MEMORY = 640 * 1024 * 1024
MAX_FILES = 100
MAX_BYTES = 5 * 1024 * 1024
MAX_ANSWER = 1024 * 1024
MOST_PRINTED = 64 * 1024 * 1024  # an honest painter may print a lot while it works
ENVIRONMENT = {
    "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
    # NumPy must not try to start threads, because the painter may not have any.
    "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
}  # fmt: skip
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(100_000, 2_000_000)


class Refused(ValueError):
    """The submission can't be used at all."""


class Stopped(RuntimeError):
    """The painter crashed, ran out of time or stopped answering."""


def install(source: Path) -> None:
    """Copy plain files only, so a link can't point at anything of ours."""
    if source.is_symlink() or not source.is_dir():
        raise Refused("the folder painter/ is missing")
    files = size = 0
    for folder, _, names in os.walk(source):
        target = HOME / Path(folder).relative_to(source)
        target.mkdir(parents=True, exist_ok=True)
        target.chmod(0o755)
        for name in names:
            info = os.lstat(Path(folder, name))
            if not stat.S_ISREG(info.st_mode):
                continue
            files, size = files + 1, size + info.st_size
            if files > MAX_FILES or size > MAX_BYTES:
                raise Refused(f"painter/ is over 5 MB or {MAX_FILES} files")
            shutil.copyfile(Path(folder, name), target / name)
            (target / name).chmod(0o644)
    if not (HOME / "painter.py").is_file():
        raise Refused("painter/painter.py is missing")


def _enter() -> None:
    os.setsid()
    os.chroot(JAIL)
    os.chdir("/painter")
    for limit, value in (
        (resource.RLIMIT_AS, MEMORY),
        (resource.RLIMIT_FSIZE, MOST_PRINTED),
        (resource.RLIMIT_NPROC, 1),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(limit, (value, value))
    os.setgroups([])
    os.setgid(USER)
    os.setuid(USER)


class Program:
    """One painter in one process for one world."""

    def __init__(self) -> None:
        self._errors: IO[bytes] = tempfile.TemporaryFile()
        self._waiting = b""
        self._process = subprocess.Popen(
            ["/usr/local/bin/python", "/run_painter.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._errors,
            env=ENVIRONMENT,
            bufsize=0,
            preexec_fn=_enter,  # noqa: PLW1509 - the verifier has no threads
        )
        if self._process.stdin is None or self._process.stdout is None:
            raise RuntimeError("the painter has no pipes")
        self._in, self._out = self._process.stdin.fileno(), self._process.stdout.fileno()
        os.set_blocking(self._in, False)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self._process.kill()
        self._process.communicate()
        self._errors.close()

    def ask(self, question: bytes, seconds: float) -> bytes:
        """The next line of the painter's answers. One that never reads must not block us either."""
        question, end = question + b"\n", time.monotonic() + seconds
        while question or b"\n" not in self._waiting:
            left = end - time.monotonic()
            if left <= 0:
                raise Stopped("out of time")
            readable, writable, _ = select.select([self._out], [self._in] if question else [], [], left)
            if writable:
                try:
                    question = question[os.write(self._in, question) :]
                except BrokenPipeError:
                    raise Stopped(self._last_words()) from None
            if readable:
                more = os.read(self._out, 65536)
                if not more:
                    raise Stopped(self._last_words())
                self._waiting += more
                if len(self._waiting) > MAX_ANSWER:
                    raise Stopped("it answers without being asked, or far too much")
        line, _, self._waiting = self._waiting.partition(b"\n")
        return line

    def _last_words(self) -> str:
        try:
            self._process.wait(5)
        except subprocess.TimeoutExpired:
            return "it closed its pipes and went on running"
        self._errors.seek(max(0, self._errors.seek(0, os.SEEK_END) - 300))
        lines = self._errors.read().decode(errors="replace").strip().splitlines()
        return f"it stopped: {lines[-1][:200] if lines else self._process.returncode}"
