"""A system call filter against hidden channels between two bots: sockets, shared memory, queues, file locks.

It is a classic BPF program for seccomp, set by the process itself before it runs submitted code. It cannot be
taken off again, and refused calls fail with "operation not permitted".
"""

from __future__ import annotations

import ctypes
import os
import platform
import struct

PR_SET_SECCOMP, PR_SET_NO_NEW_PRIVS, SECCOMP_MODE_FILTER = 22, 38, 2
LOAD, JUMP_EQUAL, JUMP_AT_LEAST, RETURN = 0x20, 0x15, 0x35, 0x06
ALLOW, REFUSE = 0x7FFF0000, 0x00050000 | 1  # EPERM
X32 = 0x40000000  # a second numbering of the same calls on x86-64

# The machine's audit number, then: socket, socketpair, shmget, semget, msgget, mq_open, flock, inotify_init1,
# io_uring_setup, memfd_create, pidfd_getfd, and on x86-64 the older inotify_init.
MACHINES: dict[str, tuple[int, tuple[int, ...]]] = {
    "x86_64": (0xC000003E, (41, 53, 29, 64, 68, 240, 73, 294, 425, 319, 438, 253)),
    "aarch64": (0xC00000B7, (198, 199, 194, 190, 186, 180, 32, 26, 425, 279, 438)),
}


class Program(ctypes.Structure):
    _fields_ = (("length", ctypes.c_ushort), ("filter", ctypes.c_char_p))


def _rules(audit: int, refused: tuple[int, ...]) -> bytes:
    def rule(code: int, yes: int, no: int, value: int) -> bytes:
        return struct.pack("HBBI", code, yes, no, value)

    count = len(refused)
    rules = [
        rule(LOAD, 0, 0, 4),  # the machine this call was made for
        rule(JUMP_EQUAL, 0, count + 3, audit),
        rule(LOAD, 0, 0, 0),  # the number of the call
        rule(JUMP_AT_LEAST, count + 1, 0, X32),
        *(rule(JUMP_EQUAL, count - n, 0, number) for n, number in enumerate(refused)),
        rule(RETURN, 0, 0, ALLOW),
        rule(RETURN, 0, 0, REFUSE),
    ]
    return b"".join(rules)


RULES = _rules(*MACHINES[platform.machine()])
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
