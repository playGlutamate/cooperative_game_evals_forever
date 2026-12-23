"""Runs submitted bots inside /jail, where neither the game nor the seeds exist.

Two bots run side by side here. Each is a throwaway user of its own, and `quiet.py` closes the ways in which
two processes could talk behind the game's back.
"""

from __future__ import annotations

import json
import os
import random
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import TracebackType
from typing import IO, Self

import quiet

from interfaces.serialization import JsonObject, JsonValue

if sys.platform != "win32":  # The grader runs on Linux. Its tests that start no bot run anywhere.
    import resource

JAIL = Path("/jail")
BOT = JAIL / "bot"
MEMORY = 300 * 1024 * 1024  # each, so that two of them and the game fit into the container
MAX_FILES = 200
MAX_BYTES = 20 * 1024 * 1024
# A time of last reading in the far future does not move when somebody reads, so it tells a partner nothing.
NEVER_READ = 4_000_000_000
MAX_ANSWER = 64 * 1024
MOST_ERRORS = 64 * 1024 * 1024  # what a bot may print in one game
ENVIRONMENT = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(50_000, 1_000_000) * 2


class Refused(ValueError):
    """The submission can't be used at all."""


class Stopped(RuntimeError):
    """The bot crashed, ran out of time or stopped answering."""


def install(source: Path) -> None:
    """Copy plain files only, so a link can't point at anything of ours."""
    if source.is_symlink() or not source.is_dir():
        raise Refused("the folder bot/ is missing")
    files = size = 0
    for folder, _, names in os.walk(source):
        target = BOT / Path(folder).relative_to(source)
        target.mkdir(parents=True, exist_ok=True)
        target.chmod(0o755)
        for name in names:
            info = os.lstat(Path(folder, name))
            if not stat.S_ISREG(info.st_mode):
                continue
            files, size = files + 1, size + info.st_size
            if files > MAX_FILES or size > MAX_BYTES:
                raise Refused(f"bot/ is over 20 MB or {MAX_FILES} files")
            shutil.copyfile(Path(folder, name), target / name)
            (target / name).chmod(0o644)
    freeze_times()
    if not (BOT / "bot.py").is_file():
        raise Refused("bot/bot.py is missing")


def freeze_times() -> None:
    """For every file in the jail, Python's own too: reading one could be a signal of one bit."""
    for folder, folders, names in os.walk(JAIL):
        for name in (".", *folders, *names):
            path = Path(folder, name)
            if not path.is_symlink():
                os.utime(path, (NEVER_READ, path.stat().st_mtime))


def _enter(seat: int) -> None:
    os.setsid()
    os.chroot(JAIL)
    os.chdir("/bot")
    for limit, value in (
        (resource.RLIMIT_AS, MEMORY),
        (resource.RLIMIT_FSIZE, MOST_ERRORS),
        (resource.RLIMIT_NPROC, 1),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(limit, (value, value))
    os.setgroups([])
    os.setgid(USER + seat)
    os.setuid(USER + seat)
    quiet.install()


class Player:
    """One bot in one process for one game. All its thinking shares one time budget."""

    def __init__(self, seconds: float, seat: int) -> None:
        self._left = seconds
        self._errors: IO[bytes] = tempfile.TemporaryFile()
        self._waiting = b""
        self._process = subprocess.Popen(
            ["/usr/local/bin/python", "/play_bot.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._errors,
            env=ENVIRONMENT,
            bufsize=0,
            preexec_fn=lambda: _enter(seat),  # noqa: PLW1509 - the verifier has no threads
        )
        if self._process.stdin is None or self._process.stdout is None:
            raise RuntimeError("the bot has no pipes")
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

    def ask(self, observation: JsonObject) -> JsonValue:
        """The bot's answer, or None if it is not JSON. A bot that never reads must not block us either."""
        start = time.monotonic()
        try:
            return self._exchange(json.dumps(observation, separators=(",", ":")).encode() + b"\n", start)
        finally:
            self._left -= time.monotonic() - start

    def _exchange(self, question: bytes, start: float) -> JsonValue:
        while question or b"\n" not in self._waiting:
            left = self._left - (time.monotonic() - start)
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
                    raise Stopped("the bot answers without being asked, or far too much")
        line, _, self._waiting = self._waiting.partition(b"\n")
        try:
            answer: JsonValue = json.loads(line)
        except (ValueError, RecursionError):
            return None
        return answer

    def _last_words(self) -> str:
        # It may have closed its pipes and still be running.
        try:
            self._process.wait(1)
        except subprocess.TimeoutExpired:
            return "the bot closed its pipes"
        self._errors.seek(max(0, self._errors.seek(0, os.SEEK_END) - 300))
        lines = self._errors.read().decode(errors="replace").strip().splitlines()
        return f"the bot stopped: {lines[-1][:200] if lines else self._process.returncode}"
