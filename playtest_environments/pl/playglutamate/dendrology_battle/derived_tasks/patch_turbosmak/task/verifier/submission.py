"""Run the submitted ROM. It is hostile data: only a child process without any rights ever loads it."""

from __future__ import annotations

import os
import random
import resource
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from record import Step

MAX_BYTES = 1024 * 1024
BATTLE_SEC = 25.0
TOTAL_SEC = 150.0
MEMORY = 512 * 1024 * 1024
OUTPUT = 256 * 1024 * 1024
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(100_000, 2_000_000)


class Refused(ValueError):
    """There is no ROM here to grade."""


def fetch(source: Path) -> bytes:
    """A plain file only, so a link cannot point at anything of ours."""
    try:
        info = os.lstat(source)
    except OSError:
        raise Refused("there is no patched.gba") from None
    if not stat.S_ISREG(info.st_mode):
        raise Refused("patched.gba is not a plain file")
    if not 0 < info.st_size <= MAX_BYTES:
        raise Refused(f"patched.gba has {info.st_size} bytes; the limit is {MAX_BYTES}")
    return source.read_bytes()


def _drop_rights() -> None:
    os.setsid()
    for limit, value in (
        (resource.RLIMIT_AS, MEMORY),
        (resource.RLIMIT_FSIZE, OUTPUT),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NPROC, 1),
    ):
        resource.setrlimit(limit, (value, value))
    os.setgroups([])
    os.setgid(USER)
    os.setuid(USER)


class Submission:
    """Plays battles with the submitted ROM. All of them share one time budget."""

    def __init__(self, rom: bytes) -> None:
        self._folder = Path(tempfile.mkdtemp(prefix="submission-"))
        self._folder.chmod(0o755)
        self._rom = self._folder / "patched.gba"
        self._rom.write_bytes(rom)
        self._rom.chmod(0o444)
        self._deadline = time.monotonic() + TOTAL_SEC
        self.problem = ""

    def close(self) -> None:
        shutil.rmtree(self._folder, ignore_errors=True)

    def play(self, seed: int, letters: str, *, versus: bool, film: bool = False) -> list[Step]:
        """As many steps as came out before it ended, crashed or hung."""
        self.problem = ""
        limit = min(BATTLE_SEC, self._deadline - time.monotonic())
        if limit <= 0:
            self.problem = "no time left: earlier battles took too long"
            return []
        with tempfile.TemporaryFile() as out:
            process = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("record.py")), str(self._rom),
                 str(int(versus)), str(seed), letters, str(int(film))],
                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.DEVNULL, cwd="/",
                # Only root can give rights up. Tests on a developer's computer run ROMs of their own.
                preexec_fn=_drop_rights if os.getuid() == 0 else None,  # noqa: PLW1509 - no threads here
            )  # fmt: skip
            try:
                if process.wait(limit) != 0:
                    self.problem = "the game stopped answering or crashed the emulator"
            except subprocess.TimeoutExpired:
                self.problem = f"the battle took more than {limit:.0f} seconds"
                process.kill()
                process.wait()
            out.seek(0)
            return list(iter(lambda: Step.read(out), None))
