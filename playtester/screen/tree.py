"""Ends a program together with everything that it has started. `npm run dev`, for example, is only the
messenger: the server is its child, and would go on and keep the port."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def _parents() -> dict[int, int]:
    """Each process and the one that started it."""
    found: dict[int, int] = {}
    if sys.platform == "linux":
        for file in Path("/proc").glob("[0-9]*/stat"):
            with contextlib.suppress(OSError, ValueError, IndexError):
                # The name stands in brackets and may hold anything.
                found[int(file.parent.name)] = int(file.read_text().rpartition(")")[2].split()[1])
        return found
    with contextlib.suppress(OSError):
        listed = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
        for line in listed.splitlines():
            pid, parent = line.split()
            found[int(pid)] = int(parent)
    return found


def _family(pid: int) -> list[int]:
    parents, family = _parents(), [pid]
    for one in family:  # it grows while we go through it
        family += [child for child, parent in parents.items() if parent == one and child not in family]
    return family


def _lives(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def end_tree(process: subprocess.Popen[bytes], seconds: float = 5) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
        process.wait()
        return
    family = _family(process.pid)
    for how, patience in ((signal.SIGTERM, seconds), (signal.SIGKILL, 2.0)):
        for pid in family:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.kill(pid, how)
        end = time.monotonic() + patience
        while time.monotonic() < end:
            process.poll()  # or it would stay in the list of processes
            family = [pid for pid in family if _lives(pid)]
            if not family:
                return
            time.sleep(0.02)
