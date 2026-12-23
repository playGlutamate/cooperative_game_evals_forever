"""Runs the submitted program as a throwaway user inside /jail, where neither the game nor the seeds exist."""

from __future__ import annotations

import os
import random
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

if sys.platform != "win32":  # The grader runs on Linux. Its tests that start no program run anywhere.
    import resource

JAIL = Path("/jail")
PLANNER = JAIL / "planner"
MEMORY = 512 * 1024 * 1024
MAX_FILES = 200
MAX_BYTES = 20 * 1024 * 1024
# What a program may print. Beyond it, printing raises an error in the program.
MOST_PRINTED = 4 * 1024 * 1024
ENVIRONMENT = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(100_000, 2_000_000)


class Refused(ValueError):
    """The submission can't be used at all."""


@dataclass(frozen=True, slots=True)
class Printed:
    """What the program wrote before it ended, and why it ended if that was not of its own accord."""

    output: bytes
    problem: str


def install(source: Path, target: Path = PLANNER) -> None:
    """Copy plain files only, so a link can't point at anything of ours."""
    if source.is_symlink() or not source.is_dir():
        raise Refused("the folder planner/ is missing")
    files = size = 0
    for folder, _, names in os.walk(source):
        here = target / Path(folder).relative_to(source)
        here.mkdir(parents=True, exist_ok=True)
        here.chmod(0o755)
        for name in names:
            info = os.lstat(Path(folder, name))
            if not stat.S_ISREG(info.st_mode):
                continue
            files, size = files + 1, size + info.st_size
            if files > MAX_FILES or size > MAX_BYTES:
                raise Refused(f"planner/ is over 20 MB or {MAX_FILES} files")
            shutil.copyfile(Path(folder, name), here / name)
            (here / name).chmod(0o644)
    if not (target / "planner.py").is_file():
        raise Refused("planner/planner.py is missing")


def _enter() -> None:
    os.chroot(JAIL)
    os.chdir("/planner")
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


def run(question: bytes, seconds: float) -> Printed:
    with (
        tempfile.TemporaryFile() as asked,
        tempfile.TemporaryFile() as told,
        tempfile.TemporaryFile() as errors,
    ):
        asked.write(question)
        asked.seek(0)
        process = subprocess.Popen(
            ["/usr/local/bin/python", "planner.py"],
            stdin=asked,
            stdout=told,
            stderr=errors,
            env=ENVIRONMENT,
            start_new_session=True,
            preexec_fn=_enter,  # noqa: PLW1509 - the verifier has no threads
        )
        problem = ""
        try:
            if process.wait(seconds) != 0:
                errors.seek(max(0, errors.seek(0, os.SEEK_END) - 300))
                lines = errors.read().decode(errors="replace").strip().splitlines()
                problem = f"it stopped: {lines[-1][:200] if lines else process.returncode}"
        except subprocess.TimeoutExpired:
            problem = "its time was up"
        finally:
            process.kill()
            process.wait()
        told.seek(0)
        return Printed(told.read(MOST_PRINTED), problem)
