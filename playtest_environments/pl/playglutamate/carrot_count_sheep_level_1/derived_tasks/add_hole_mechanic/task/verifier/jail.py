"""Run submitted code as a throwaway user inside /jail, where neither the reference nor /verdict exists."""

from __future__ import annotations

import json
import os
import random
import resource
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from interfaces.serialization import JsonObject, JsonValue, canonical_json

JAIL = Path("/jail")
GAME = JAIL / "game" / "environment"
LEVELS = JAIL / "levels"
STAGE_SEC = 9.0
TOTAL_SEC = 36.0
MEMORY = 512 * 1024 * 1024
OUTPUT = 48 * 1024 * 1024
ENVIRONMENT = {
    "PYTHONPATH": "/game:/game/environment",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONHASHSEED": "0",
}
MAX_FILES = 2000
MAX_BYTES = 20 * 1024 * 1024
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(100_000, 2_000_000)


class Refused(ValueError):
    """The submission can't be used at all."""


def install(source: Path) -> None:
    """Copy plain files only, so a link can't point at anything of ours."""
    if source.is_symlink() or not source.is_dir():
        raise Refused("environment/ is missing")
    files = size = 0
    for folder, _, names in os.walk(source):
        target = GAME / Path(folder).relative_to(source)
        target.mkdir(parents=True, exist_ok=True)
        for name in names:
            info = os.lstat(Path(folder, name))
            if not stat.S_ISREG(info.st_mode):
                continue
            files, size = files + 1, size + info.st_size
            if files > MAX_FILES or size > MAX_BYTES:
                raise Refused("environment/ is over 20 MB or 2,000 files")
            shutil.copyfile(Path(folder, name), target / name)


def level_file(text: str) -> str:
    """Store a level where the submission can read it and return its path inside the jail."""
    LEVELS.mkdir(exist_ok=True)
    path = LEVELS / f"{len(list(LEVELS.iterdir()))}.txt"
    path.write_text(text, encoding="utf-8")
    return f"/{path.relative_to(JAIL)}"


def _enter() -> None:
    os.setsid()
    os.chroot(JAIL)
    os.chdir("/")
    for limit, value in (
        (resource.RLIMIT_AS, MEMORY),
        (resource.RLIMIT_FSIZE, OUTPUT),
        (resource.RLIMIT_NPROC, 1),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(limit, (value, value))
    os.setgroups([])
    os.setgid(USER)
    os.setuid(USER)


class Player:
    """Hands cases to submitted code. All runs share one time budget."""

    def __init__(self) -> None:
        self._deadline = time.monotonic() + TOTAL_SEC
        self.problem = ""

    def answers(self, cases: list[JsonObject]) -> list[JsonValue]:
        """One answer per case. None means there was no usable answer."""
        limit = min(STAGE_SEC, self._deadline - time.monotonic())
        found: list[JsonValue] = [None] * len(cases)
        if limit <= 0:
            return found
        with (
            tempfile.TemporaryFile() as asked,
            tempfile.TemporaryFile() as out,
            tempfile.TemporaryFile() as err,
        ):
            asked.write(json.dumps(cases).encode())
            asked.seek(0)
            process = subprocess.Popen(
                ["/usr/local/bin/python", "/play_cases.py"],
                stdin=asked,
                stdout=out,
                stderr=err,
                env=ENVIRONMENT,
                preexec_fn=_enter,  # noqa: PLW1509 - the verifier has no threads
            )
            try:
                process.wait(limit)
            except subprocess.TimeoutExpired:
                self.problem = "the game ran out of time"
                process.kill()
                process.wait()
            if process.returncode > 0:
                err.seek(max(0, err.seek(0, os.SEEK_END) - 300))
                lines = err.read().decode(errors="replace").strip().splitlines()
                self.problem = f"the game crashed: {lines[-1][:200] if lines else process.returncode}"
            out.seek(0)
            for line in out.read(OUTPUT).splitlines():
                try:
                    number, answer = json.loads(line)
                    if type(number) is int and 0 <= number < len(cases):
                        found[number] = answer
                except (ValueError, TypeError, RecursionError):
                    continue
        return found


def same(answer: JsonValue, expected: JsonValue) -> bool:
    """Strict: `true` is not 1, and 1.0 is not 1."""
    try:
        return canonical_json(answer) == canonical_json(expected)
    except (ValueError, TypeError, RecursionError):
        return False
