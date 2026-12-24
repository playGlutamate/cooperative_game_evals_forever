"""Starts a program on this machine, keeps the end of what it prints, and ends it with everything it started.

It has the same shape as a box of `playtester.containers`, so a game does not know which one runs it.
"""

from __future__ import annotations

import collections
import contextlib
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from playtester.game import GameNotStarted

LOG_LINES = 400
LINE_LENGTH = 2000


class Box(Protocol):
    @property
    def exit_code(self) -> int | None: ...

    def log(self, lines: int = 50) -> str: ...

    def wait(self, seconds: float) -> int | None: ...

    def close(self) -> None: ...


def command_words(command: str | Sequence[str]) -> list[str]:
    """A command as a list. Backslashes stay as they are on Windows, where paths have them."""
    if not isinstance(command, str):
        return list(command)
    words = shlex.split(command, posix=os.name != "nt")
    return [word.strip('"') for word in words] if os.name == "nt" else words


class LocalBox:
    def __init__(self, command: str | Sequence[str], *, folder: Path, env: Mapping[str, str]) -> None:
        words = command_words(command)
        if words[0] in ("python", "python3"):
            # the Python that runs us, so that a game finds the same packages
            words[0] = sys.executable
        environment = {**os.environ, **env}
        here = folder / words[0]
        program = (
            str(here.resolve()) if here.is_file() else shutil.which(words[0], path=environment.get("PATH"))
        )
        if program is None:
            raise GameNotStarted(
                f"There is no program `{words[0]}`, neither in {folder} nor on this machine's PATH.",
                "Install it, or change `command` in playtester.toml.",
            )
        self._lines: collections.deque[str] = collections.deque(maxlen=LOG_LINES)
        try:
            self._process = subprocess.Popen(
                [program, *words[1:]],
                cwd=folder,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                start_new_session=True,
            )
        except OSError as error:
            raise GameNotStarted(f"`{words[0]}` cannot be started: {error.strerror}.") from error
        self._reader = threading.Thread(target=self._read, daemon=True, name="playtester-log")
        self._reader.start()

    def _read(self) -> None:
        assert self._process.stdout is not None
        with contextlib.suppress(ValueError, OSError):
            for line in self._process.stdout:
                self._lines.append(line.rstrip("\n")[:LINE_LENGTH])

    @property
    def exit_code(self) -> int | None:
        return self._process.poll()

    def log(self, lines: int = 50) -> str:
        if self.exit_code is not None:
            self._reader.join(timeout=1)
        return "\n".join(list(self._lines)[-lines:])

    def wait(self, seconds: float) -> int | None:
        with contextlib.suppress(subprocess.TimeoutExpired):
            self._process.wait(seconds)
        return self.exit_code

    def close(self) -> None:
        self._end(force=False)
        self.wait(2)
        # also when the program itself has ended: something that it started may still run
        self._end(force=True)
        self.wait(5)
        self._reader.join(timeout=1)

    def _end(self, *, force: bool) -> None:
        if sys.platform == "win32":
            if self._process.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self._process.pid)], capture_output=True)
        else:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self._process.pid, signal.SIGKILL if force else signal.SIGTERM)
