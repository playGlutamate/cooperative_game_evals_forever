"""Carries connections and a program's output over two pipes, so that a container needs no network at all.

The same file runs on both sides. Inside the container it is the first program: it listens on the container's
own loopback, starts the game and sends every byte through its standard output. Outside, `Link` does the other
half. It uses only the standard library and works with Python 3.8, so that it runs in almost any image.

A frame is a kind (1 byte), a channel (4), a length (4) and that many bytes.
"""

from __future__ import annotations

import contextlib
import errno
import json
import os
import queue
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import IO, Any

HEADER = struct.Struct(">BII")
NOTE, LOG, OPEN, DATA, CLOSE = range(5)
CHUNK = 64 * 1024
MAX_FRAME = 1024 * 1024
MAX_CHANNELS = 64
# What one connection may have waiting before it is dropped: enough for the longest message of the protocol.
WAITING = 80 * 1024 * 1024 // CHUNK
LOOPBACK = "127.0.0.1"


class Channel:
    """One connection. Reads and writes in threads of its own, so a slow one does not hold up the others."""

    def __init__(self, link: Link, number: int) -> None:
        self._link = link
        self._number = number
        self._outgoing: queue.Queue[bytes | None] = queue.Queue(WAITING)
        self._socket: socket.socket | None = None
        self._halves = 2
        self._lock = threading.Lock()

    def attach(self, connection: socket.socket) -> None:
        with contextlib.suppress(OSError):
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._socket = connection
        for half in (self._read, self._write):
            threading.Thread(target=half, daemon=True).start()

    def give(self, data: bytes | None) -> None:
        """None is the end of what the other side has to say."""
        try:
            self._outgoing.put_nowait(data)
        except queue.Full:
            # Whoever should read this does not. Waiting here would stop every other connection too.
            self.cut()

    def cut(self) -> None:
        if self._socket is not None:
            with contextlib.suppress(OSError):
                self._socket.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(queue.Empty):
            while True:
                self._outgoing.get_nowait()
        self._outgoing.put_nowait(None)

    def _read(self) -> None:
        assert self._socket is not None
        try:
            while data := self._socket.recv(CHUNK):
                self._link.send(DATA, self._number, data)
        except OSError:
            pass
        self._link.send(CLOSE, self._number)
        self._half_done()

    def _write(self) -> None:
        assert self._socket is not None
        try:
            while (data := self._outgoing.get()) is not None:
                self._socket.sendall(data)
            self._socket.shutdown(socket.SHUT_WR)
        except OSError:
            self.cut()
        self._half_done()

    def _half_done(self) -> None:
        with self._lock:
            self._halves -= 1
            last = self._halves == 0
        if last and self._socket is not None:
            self._socket.close()
            self._link.forget(self._number)


class Link:
    """One end of the two pipes. `reach` says where a connection that the other side opens may go."""

    def __init__(
        self,
        incoming: IO[bytes],
        outgoing: IO[bytes],
        *,
        first_channel: int,
        reach: Callable[[int], socket.socket],
        on_note: Callable[[dict[str, Any]], None],
        on_log: Callable[[bytes], None] = lambda _: None,
    ) -> None:
        self._incoming, self._outgoing = incoming, outgoing
        self._reach, self._on_note, self._on_log = reach, on_note, on_log
        self._channels: dict[int, Channel] = {}
        self._next = first_channel
        self._lock = threading.Lock()
        self._sending = threading.Lock()

    def send(self, kind: int, channel: int = 0, data: bytes = b"") -> None:
        with self._sending, contextlib.suppress(OSError, ValueError):
            self._outgoing.write(HEADER.pack(kind, channel, len(data)) + data)
            self._outgoing.flush()

    def note(self, **values: Any) -> None:
        self.send(NOTE, 0, json.dumps(values).encode())

    def forget(self, number: int) -> None:
        with self._lock:
            self._channels.pop(number, None)

    def carry(self, connection: socket.socket, port: int) -> None:
        """Lead a connection made here to `port` on the other side."""
        with self._lock:
            if len(self._channels) >= MAX_CHANNELS:
                connection.close()
                return
            number, self._next = self._next, self._next + 2
            channel = self._channels[number] = Channel(self, number)
        self.send(OPEN, number, str(port).encode())
        channel.attach(connection)

    def listen(self, port: int, there: int) -> int:
        """Accept connections on `port` here (0: any free one) and lead them to `there`."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name != "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind((LOOPBACK, port))
            listener.listen(16)
        except OSError:
            listener.close()
            raise

        def accept() -> None:
            while True:
                try:
                    connection, _ = listener.accept()
                except OSError:
                    return
                self.carry(connection, there)

        threading.Thread(target=accept, daemon=True).start()
        return int(listener.getsockname()[1])

    def run(self) -> None:
        """Until the other side goes away. Whatever comes from there is not trusted to be well made."""
        while header := self._exactly(HEADER.size):
            kind, number, length = HEADER.unpack(header)
            if length > MAX_FRAME:
                break
            data = self._exactly(length) if length else b""
            if data is None:
                break
            self._take(kind, number, data)
        with self._lock:
            open_channels = list(self._channels.values())
        for channel in open_channels:
            channel.cut()

    def _exactly(self, count: int) -> bytes | None:
        parts = bytearray()
        while len(parts) < count:
            try:
                part = self._incoming.read(count - len(parts))
            except (OSError, ValueError):
                return None
            if not part:
                return None
            parts += part
        return bytes(parts)

    def _take(self, kind: int, number: int, data: bytes) -> None:
        if kind == NOTE:
            with contextlib.suppress(ValueError):
                note = json.loads(data)
                if isinstance(note, dict):
                    self._on_note(note)
        elif kind == LOG:
            self._on_log(data)
        elif kind == OPEN:
            self._opened(number, data)
        elif channel := self._channels.get(number):
            channel.give(data if kind == DATA else None)

    def _opened(self, number: int, data: bytes) -> None:
        with self._lock:
            if number in self._channels or len(self._channels) >= MAX_CHANNELS:
                self.send(CLOSE, number)
                return
            channel = self._channels[number] = Channel(self, number)

        def connect() -> None:
            try:
                connection = self._reach(int(data))
            except (OSError, ValueError):
                self.forget(number)
                self.send(CLOSE, number)
                return
            channel.attach(connection)

        # In a thread, because a connection may take long, and what arrives meanwhile waits in the channel.
        threading.Thread(target=connect, daemon=True).start()


def connect_to(port: int) -> socket.socket:
    connection = socket.create_connection((LOOPBACK, port), timeout=10)
    connection.settimeout(None)
    return connection


# From here on: what happens inside the container, and on a Linux machine without a screen.


class ScreenError(RuntimeError):
    """The virtual screen did not start."""


def start_screen(size: str, env: Mapping[str, str]) -> tuple[dict[str, str], list[subprocess.Popen[bytes]]]:
    """A screen that nobody sees, and sound that nobody hears. Returns the variables that lead to them."""
    server = shutil.which("Xvfb")
    if server is None:
        raise ScreenError("Xvfb is not installed")
    reading, writing = os.pipe()
    command = [
        server,
        "-displayfd",
        str(writing),
        "-screen",
        "0",
        f"{size}x24",
        "-nolisten",
        "tcp",
        "-noreset",
    ]
    screen = subprocess.Popen(
        [*command, "+extension", "GLX", "+extension", "RANDR"],
        env=dict(env), pass_fds=[writing], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, start_new_session=True,
    )  # fmt: skip
    os.close(writing)
    with os.fdopen(reading, "rb") as answer:
        # Ends when Xvfb is ready, and also when it dies.
        number = answer.readline().strip().decode()
    if not number:
        raise ScreenError(f"Xvfb did not start with a screen of {size}")
    found = {"DISPLAY": f":{number}"}
    helpers = [screen]
    if server := shutil.which("pulseaudio"):
        sound = [
            server,
            "-n",
            "--daemonize=no",
            "--exit-idle-time=-1",
            "--disable-shm=yes",
            "--log-target=null",
        ]
        place = f"{env['XDG_RUNTIME_DIR']}/pulse/native"
        # A sink that throws the sound away at the speed at which a loudspeaker would play it.
        modules = ["module-null-sink", f"module-native-protocol-unix auth-anonymous=1 socket={place}"]
        for module in modules:
            sound += ["-L", module]
        helpers.append(
            subprocess.Popen(
                sound, env={**env, **found}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
        )  # fmt: skip
        found["PULSE_SERVER"] = f"unix:{place}"
        _until(lambda: os.path.exists(place), 5)
    return found, helpers


def _until(ready: Callable[[], bool], seconds: float) -> None:
    end = time.monotonic() + seconds
    while not ready() and time.monotonic() < end:
        time.sleep(0.01)


def _killed_for_memory() -> bool:
    for path, word in (("memory.events", "oom_kill "), ("memory/memory.oom_control", "oom_kill ")):
        with contextlib.suppress(OSError), open(f"/sys/fs/cgroup/{path}", encoding="ascii") as file:
            return any(line.startswith(word) and int(line.split()[1]) > 0 for line in file)
    return False


def _open_ports(plan: dict[str, Any], link: Link) -> dict[str, Any]:
    """Listen where the program will look for the tester. Returns the plan with the addresses that hold here.

    The number was free outside. In here a server or another player may have it, also for a connection that
    goes out, since players share one loopback. Then any free one does, if the program is told.
    """
    for port in plan["ports"]:
        try:
            link.listen(port, port)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
            old, new = re.compile(rf"\b127\.0\.0\.1:{port}\b"), f"{LOOPBACK}:{link.listen(0, port)}"
            command = [old.sub(new, word) for word in plan["command"]]
            env = {name: old.sub(new, value) for name, value in plan["env"].items()}
            plan = {**plan, "command": command, "env": env}
    return plan


def _start(plan: dict[str, Any], link: Link) -> int:
    plan = _open_ports(plan, link)
    env = {**os.environ, **plan["env"]}
    for name in ("HOME", "XDG_RUNTIME_DIR"):
        os.makedirs(env[name], mode=0o700, exist_ok=True)
    if plan["screen"] and shutil.which("Xvfb") is None:
        link.send(LOG, 0, b"playtester: this image has no Xvfb, so the game has no screen\n")
    elif plan["screen"]:
        found, _ = start_screen(plan["screen"], env)
        env = {**env, **found, **plan["env"]}
    command: Sequence[str] = plan["command"]
    program = subprocess.Popen(
        command, cwd=plan["cwd"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, start_new_session=True,
    )  # fmt: skip
    assert program.stdout is not None
    output = program.stdout.fileno()

    def copy_log() -> None:
        while data := os.read(output, CHUNK):
            link.send(LOG, 0, data)

    logging = threading.Thread(target=copy_log, daemon=True)
    logging.start()

    def reap() -> None:
        """This is the container's first process, so everything that loses its parent ends here."""
        while True:
            try:
                ended, status = os.wait()
            except ChildProcessError:
                return
            if ended == program.pid:
                # A child that lives on may hold the pipe open, so the last words get only a moment.
                logging.join(0.5)
                code = os.waitstatus_to_exitcode(status) if sys.version_info >= (3, 9) else status >> 8
                link.note(exit=code, memory=_killed_for_memory())

    threading.Thread(target=reap, daemon=True).start()
    return program.pid


def main() -> None:
    """Nothing else may write to our standard output, so it is moved out of the way first."""
    outgoing = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)

    def on_note(note: dict[str, Any]) -> None:
        if "start" in note:
            try:
                link.note(started=_start(note["start"], link))
            except (OSError, ScreenError) as error:
                link.note(failed=str(error), errno=getattr(error, "errno", None))

    link = Link(sys.stdin.buffer, outgoing, first_channel=2, reach=connect_to, on_note=on_note)
    link.note(ready=True)
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    link.run()
    # The tester has gone. When the first process ends, the container and everything in it ends too.
    os._exit(0)


if __name__ == "__main__":
    main()
