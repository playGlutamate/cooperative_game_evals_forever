"""How a command is started, and on Windows ended. Standard library only: the screen driver uses this in a
container too."""

from __future__ import annotations

import contextlib
import shutil
import subprocess
import sys
from collections.abc import Sequence


def startable(command: Sequence[str], path: str | None = None) -> list[str]:
    """On Windows, `npm` is a file npm.cmd, and Python by itself starts only what ends in .exe."""
    if sys.platform != "win32" or not command:
        return list(command)
    return [shutil.which(command[0], path=path) or command[0], *command[1:]]


END_SECONDS = 10.0


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _Limits(ctypes.Structure):
        """JOBOBJECT_EXTENDED_LIMIT_INFORMATION. Only `flags` is used."""

        _fields_ = [
            ("times", ctypes.c_int64 * 2),
            ("flags", wintypes.DWORD),
            ("working_set", ctypes.c_size_t * 2),
            ("processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t),
            ("priorities", wintypes.DWORD * 2),
            ("io", ctypes.c_uint64 * 6),
            ("memory", ctypes.c_size_t * 4),
        ]

    _KILL_ON_CLOSE = 0x2000
    _EXTENDED_LIMITS = 9
    _windows = ctypes.WinDLL("kernel32", use_last_error=True)
    _windows.CreateJobObjectW.restype = wintypes.HANDLE
    _windows.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _windows.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]  # fmt: skip
    _windows.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _windows.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _windows.CloseHandle.argtypes = [wintypes.HANDLE]
    _jobs: dict[int, int] = {}

    def hold(process: subprocess.Popen[bytes]) -> None:
        """What this program starts from now on ends with it, and with us. Call it right after the start."""
        job = _windows.CreateJobObjectW(None, None)
        if not job:
            return
        limits = _Limits(flags=_KILL_ON_CLOSE)
        if _windows.SetInformationJobObject(
            job, _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)
        ) and _windows.AssignProcessToJobObject(job, int(process._handle)):  # type: ignore[attr-defined]
            _jobs[process.pid] = job
        else:
            _windows.CloseHandle(job)

    def end_all(process: subprocess.Popen[bytes]) -> None:
        """The program and what it started. Never waits without a limit."""
        if job := _jobs.pop(process.pid, None):
            _windows.TerminateJobObject(job, 1)
            _windows.CloseHandle(job)
        else:
            with contextlib.suppress(subprocess.TimeoutExpired):
                command = ["taskkill", "/T", "/F", "/PID", str(process.pid)]
                subprocess.run(command, capture_output=True, timeout=END_SECONDS)
        # taskkill sometimes ends the helpers and then fails, and the program itself would stay.
        with contextlib.suppress(OSError):
            process.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(END_SECONDS)
