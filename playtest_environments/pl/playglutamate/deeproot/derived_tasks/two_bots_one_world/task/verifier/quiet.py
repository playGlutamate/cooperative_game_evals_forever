"""A system call filter against hidden channels between two bots.

It allows only the calls that Python needs to compute and to read its own files. All others fail with
"operation not permitted": sockets, shared memory, queues, file locks, signals, and all that shows or
changes how another process or the machine is doing, such as priorities, processor affinity, free
memory and free space.

It is a classic BPF program for seccomp. The process sets it on itself before it runs submitted code, and
cannot take it off again.
"""

from __future__ import annotations

import ctypes
import os
import platform
import struct

PR_SET_SECCOMP, PR_SET_NO_NEW_PRIVS, SECCOMP_MODE_FILTER = 22, 38, 2
LOAD, JUMP_EQUAL, JUMP_AT_LEAST, RETURN = 0x20, 0x15, 0x35, 0x06
ALLOW, REFUSE = 0x7FFF0000, 0x00050000 | 1  # EPERM
CALL, MACHINE, SECOND_ARGUMENT = 0, 4, 24  # places in what the kernel shows the filter
X32 = 0x40000000  # a second numbering of the same calls on x86-64

ALLOWED: dict[str, dict[str, int]] = {
    "x86_64": {
        "read": 0, "write": 1, "open": 2, "close": 3, "stat": 4, "fstat": 5, "lstat": 6, "poll": 7,
        "lseek": 8, "mmap": 9, "mprotect": 10, "munmap": 11, "brk": 12, "rt_sigaction": 13,
        "rt_sigprocmask": 14, "rt_sigreturn": 15, "ioctl": 16, "pread64": 17, "readv": 19, "writev": 20,
        "access": 21, "select": 23, "mremap": 25, "madvise": 28, "dup": 32, "dup2": 33, "nanosleep": 35,
        "getpid": 39, "execve": 59, "exit": 60, "uname": 63, "fcntl": 72, "getcwd": 79, "chdir": 80,
        "readlink": 89, "umask": 95, "gettimeofday": 96, "getrlimit": 97, "getrusage": 98, "times": 100,
        "getuid": 102, "getgid": 104, "geteuid": 107, "getegid": 108, "getppid": 110, "getgroups": 115,
        "sigaltstack": 131, "arch_prctl": 158, "gettid": 186, "time": 201, "futex": 202,
        "getdents64": 217, "set_tid_address": 218, "restart_syscall": 219, "clock_gettime": 228,
        "clock_getres": 229, "clock_nanosleep": 230, "exit_group": 231, "openat": 257,
        "newfstatat": 262, "readlinkat": 267, "faccessat": 269, "pselect6": 270, "ppoll": 271,
        "set_robust_list": 273, "dup3": 292, "prlimit64": 302, "getrandom": 318, "statx": 332,
        "rseq": 334, "close_range": 436, "faccessat2": 439,
    },
    "aarch64": {
        "getcwd": 17, "dup": 23, "dup3": 24, "fcntl": 25, "ioctl": 29, "faccessat": 48, "chdir": 49,
        "openat": 56, "close": 57, "getdents64": 61, "lseek": 62, "read": 63, "write": 64, "readv": 65,
        "writev": 66, "pread64": 67, "pselect6": 72, "ppoll": 73, "readlinkat": 78, "newfstatat": 79,
        "fstat": 80, "exit": 93, "exit_group": 94, "set_tid_address": 96, "futex": 98,
        "set_robust_list": 99, "nanosleep": 101, "clock_gettime": 113, "clock_getres": 114,
        "clock_nanosleep": 115, "restart_syscall": 128, "sigaltstack": 132, "rt_sigaction": 134,
        "rt_sigprocmask": 135, "rt_sigreturn": 139, "times": 153, "getgroups": 158, "uname": 160,
        "getrusage": 165, "umask": 166, "gettimeofday": 169, "getpid": 172, "getppid": 173,
        "getuid": 174, "geteuid": 175, "getgid": 176, "getegid": 177, "gettid": 178, "brk": 214,
        "munmap": 215, "mremap": 216, "execve": 221, "mmap": 222, "mprotect": 226, "madvise": 233,
        "prlimit64": 261, "getrandom": 278, "statx": 291, "rseq": 293, "close_range": 436,
        "faccessat2": 439,
    },
}  # fmt: skip
AUDIT = {"x86_64": 0xC000003E, "aarch64": 0xC00000B7}
# `fcntl` also locks files, and shows the locks of others. These are the commands for that.
LOCKS = (5, 6, 7, 36, 37, 38, 1024, 1025, 1026)


class Program(ctypes.Structure):
    _fields_ = (("length", ctypes.c_ushort), ("filter", ctypes.c_char_p))


def rules(machine: str) -> bytes:
    """The filter's program. A jump says how many rules to skip."""
    calls = [number for name, number in ALLOWED[machine].items() if name != "fcntl"]
    plan: list[tuple[int, int, str, str]] = [
        (LOAD, MACHINE, "", ""),
        (JUMP_EQUAL, AUDIT[machine], "", "refuse"),
        (LOAD, CALL, "", ""),
        (JUMP_AT_LEAST, X32, "refuse", ""),
        (JUMP_EQUAL, ALLOWED[machine]["fcntl"], "fcntl", ""),
        *((JUMP_EQUAL, number, "allow", "") for number in calls),
        (RETURN, REFUSE, "", ""),
        (LOAD, SECOND_ARGUMENT, "", ""),
        *((JUMP_EQUAL, command, "refuse", "") for command in LOCKS),
        (RETURN, ALLOW, "", ""),
    ]
    places = {"refuse": len(plan), "allow": len(plan) - 1, "fcntl": 6 + len(calls)}
    plan.append((RETURN, REFUSE, "", ""))

    def skip(here: int, to: str) -> int:
        return places[to] - here - 1 if to else 0

    return b"".join(
        struct.pack("HBBI", code, skip(here, yes), skip(here, no), value)
        for here, (code, value, yes, no) in enumerate(plan)
    )


RULES = rules(platform.machine())
LIBC = ctypes.CDLL(None, use_errno=True)


def install() -> None:
    program = Program(len(RULES) // 8, RULES)
    if LIBC.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) or LIBC.prctl(
        PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.byref(program), 0, 0
    ):
        raise OSError(ctypes.get_errno(), "the system call filter could not be set")
    try:
        os.close(os.memfd_create("probe"))
    except PermissionError:
        return
    raise RuntimeError("the system call filter does not work")
