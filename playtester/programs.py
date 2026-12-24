"""How a command is started, and on Windows ended. Standard library only: the screen driver uses this in a
container too."""

from __future__ import annotations

import contextlib
import shutil
import subprocess
import sys
import time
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

    class _Members(ctypes.Structure):
        """JOBOBJECT_BASIC_PROCESS_ID_LIST, with room for more than any browser starts."""

        _fields_ = [
            ("all", wintypes.DWORD),
            ("count", wintypes.DWORD),
            ("pids", ctypes.c_size_t * 1024),
        ]

    _KILL_ON_CLOSE = 0x2000
    _PROCESS_IDS = 3
    _EXTENDED_LIMITS = 9
    _WAIT_AND_ASK = 0x100000 | 0x1000  # SYNCHRONIZE and PROCESS_QUERY_LIMITED_INFORMATION
    _windows = ctypes.WinDLL("kernel32", use_last_error=True)
    _windows.CreateJobObjectW.restype = wintypes.HANDLE
    _windows.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _windows.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]  # fmt: skip
    _windows.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _windows.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _windows.CloseHandle.argtypes = [wintypes.HANDLE]
    _windows.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
    ]  # fmt: skip
    _windows.OpenProcess.restype = wintypes.HANDLE
    _windows.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _windows.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.c_void_p]
    _windows.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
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

    def _members(job: int) -> list[int]:
        """A handle to each process that is in the job now."""
        found = _Members()
        # It fails if there are more than fit, and has filled in as many as do.
        _windows.QueryInformationJobObject(job, _PROCESS_IDS, ctypes.byref(found), ctypes.sizeof(found), None)
        handles = []
        for pid in found.pids[: found.count]:
            if handle := _windows.OpenProcess(_WAIT_AND_ASK, False, pid):  # noqa: FBT003
                ours = wintypes.BOOL()
                # Its number may belong to another program by now.
                if _windows.IsProcessInJob(handle, job, ctypes.byref(ours)) and ours:
                    handles.append(handle)
                else:
                    _windows.CloseHandle(handle)
        return handles

    def _end_job(job: int) -> None:
        """Windows only begins to end a process when it is told to. The end is when its handle says so, and
        until then it may still write, or hold a file that the caller wants to delete."""
        handles = _members(job)
        _windows.TerminateJobObject(job, 1)
        handles += _members(job)  # what was started in between
        end = time.monotonic() + END_SECONDS
        for handle in handles:
            _windows.WaitForSingleObject(handle, max(0, int(1000 * (end - time.monotonic()))))
            _windows.CloseHandle(handle)
        _windows.CloseHandle(job)

    def end_all(process: subprocess.Popen[bytes]) -> None:
        """The program and what it started. Never waits without a limit."""
        if job := _jobs.pop(process.pid, None):
            _end_job(job)
        else:
            with contextlib.suppress(subprocess.TimeoutExpired):
                command = ["taskkill", "/T", "/F", "/PID", str(process.pid)]
                subprocess.run(command, capture_output=True, timeout=END_SECONDS)
        # taskkill sometimes ends the helpers and then fails, and the program itself would stay.
        with contextlib.suppress(OSError):
            process.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(END_SECONDS)
