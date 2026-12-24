"""The tester's end of the connection: waits for a game, by TCP or a WebSocket on one port, and asks it."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import json
import queue
import secrets
import socket
import struct
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any, Protocol, Self

from playtester.messages import MAX_MESSAGE

SEND_SECONDS = 30.0
HELLO_SECONDS = 120.0
"""Between a connection and its hello. An adapter may connect first and start its game then."""


class ConnectionLost(Exception):
    """The other side closed the connection."""


class NoAnswer(Exception):
    """No answer came in time."""


class BadMessage(Exception):
    """What came is not a message of the protocol."""


class Link(Protocol):
    """A way to ask one running game. A socket has one, and so has an object in this process."""

    hello: dict[str, Any]

    def ask(self, request: Mapping[str, Any], seconds: float) -> dict[str, Any]: ...

    def close(self) -> None: ...


class _Socket:
    """Exact reads with a time limit."""

    def __init__(self, raw: socket.socket, seconds: float) -> None:
        self._raw = raw
        self._buffer = bytearray()
        self.deadline = time.monotonic() + seconds

    def _more(self) -> None:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise NoAnswer
        try:
            # Look up at least once a second: not every system wakes a thread whose connection another thread
            # has closed. The next look then finds it closed.
            self._raw.settimeout(min(left, 1.0))
            data = self._raw.recv(1 << 18)
        except TimeoutError:
            return
        except OSError:
            raise ConnectionLost from None
        if not data:
            raise ConnectionLost
        self._buffer += data

    def peek(self, count: int) -> bytes:
        while len(self._buffer) < count:
            self._more()
        return bytes(self._buffer[:count])

    def exactly(self, count: int) -> bytes:
        while len(self._buffer) < count:
            self._more()
        data = bytes(self._buffer[:count])
        del self._buffer[:count]
        return data

    def until(self, mark: bytes, limit: int) -> bytes:
        looked = 0
        while (end := self._buffer.find(mark, looked)) < 0:
            looked = max(0, len(self._buffer) - len(mark))
            if len(self._buffer) > limit:
                raise BadMessage(
                    f"a message is longer than {limit // 1024 // 1024} MiB, or has no newline at its end"
                )
            self._more()
        return self.exactly(end + len(mark))[: -len(mark)]

    def send(self, data: bytes) -> None:
        try:
            self._raw.settimeout(SEND_SECONDS)
            self._raw.sendall(data)
        except OSError:
            raise ConnectionLost from None

    def close(self) -> None:
        # shutdown wakes a thread that waits in recv; close alone does not
        with contextlib.suppress(OSError):
            self._raw.shutdown(socket.SHUT_RDWR)
        self._raw.close()


class _Lines:
    def __init__(self, stream: _Socket) -> None:
        self._stream = stream

    def receive(self) -> bytes:
        while True:
            if line := self._stream.until(b"\n", MAX_MESSAGE).strip():
                return line

    def send(self, text: str) -> None:
        self._stream.send(text.encode() + b"\n")


class _WebSocket:
    """The few parts of RFC 6455 that a server needs."""

    _GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

    def __init__(self, stream: _Socket, token: str) -> None:
        self._stream = stream
        head = stream.until(b"\r\n\r\n", 1 << 16).decode("latin-1").split("\r\n")
        headers = {
            name.strip().lower(): value.strip()
            for name, _, value in (line.partition(":") for line in head[1:])
        }
        path = [*head[0].split(" "), ""][1].partition("?")[0].strip("/")
        key = headers.get("sec-websocket-key")
        if key is None or "websocket" not in headers.get("upgrade", "").lower():
            self._refuse("426 Upgrade Required", "This address is for a game's WebSocket, not for a page.")
        if not _same(path, token):
            self._refuse("403 Forbidden", "The token in the address is not the one of this run.")
        accept = base64.b64encode(
            hashlib.sha1(str(key).encode() + self._GUID, usedforsecurity=False).digest()
        ).decode()
        stream.send(
            "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n\r\n".encode()
        )

    def _refuse(self, status: str, why: str) -> None:
        self._stream.send(
            f"HTTP/1.1 {status}\r\nContent-Length: {len(why)}\r\nConnection: close\r\n\r\n{why}".encode()
        )
        raise BadMessage(why)

    def receive(self) -> bytes:
        message = bytearray()
        while True:
            first, second = self._stream.exactly(2)
            length = second & 127
            if length == 126:
                (length,) = struct.unpack(">H", self._stream.exactly(2))
            elif length == 127:
                (length,) = struct.unpack(">Q", self._stream.exactly(8))
            if length + len(message) > MAX_MESSAGE:
                raise BadMessage(f"a message is longer than {MAX_MESSAGE // 1024 // 1024} MiB")
            mask = self._stream.exactly(4) if second & 128 else b"\0\0\0\0"
            data = _unmask(self._stream.exactly(length), mask)
            kind = first & 15
            if kind == 8:
                raise ConnectionLost
            if kind == 9:
                self._frame(10, data)
            elif kind in (0, 1, 2):
                message += data
                if first & 128:
                    return bytes(message)

    def send(self, text: str) -> None:
        self._frame(1, text.encode())

    def _frame(self, kind: int, data: bytes) -> None:
        size = len(data)
        if size < 126:
            head = struct.pack(">BB", 128 | kind, size)
        elif size < 1 << 16:
            head = struct.pack(">BBH", 128 | kind, 126, size)
        else:
            head = struct.pack(">BBQ", 128 | kind, 127, size)
        self._stream.send(head + data)


def _unmask(data: bytes, mask: bytes) -> bytes:
    # one big integer is hundreds of times faster than a loop over the bytes of a picture
    size = len(data)
    pattern = (mask * (size // 4 + 1))[:size]
    return (int.from_bytes(data, "big") ^ int.from_bytes(pattern, "big")).to_bytes(size, "big")


def _same(given: object, token: str) -> bool:
    return isinstance(given, str) and hmac.compare_digest(given.encode(), token.encode())


def _read(channel: _Lines | _WebSocket) -> dict[str, Any]:
    raw = channel.receive()
    try:
        message = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BadMessage(f"a message is not JSON in UTF-8 ({error}): {raw[:80]!r}") from None
    except RecursionError:
        raise BadMessage("a message is nested too deeply") from None
    if not isinstance(message, dict):
        raise BadMessage(f"a message must be a JSON object, but is {raw[:80]!r}")
    return message


class Connection:
    """One game that has said hello."""

    def __init__(self, raw: socket.socket, token: str, hello_seconds: float = HELLO_SECONDS) -> None:
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._stream = _Socket(raw, hello_seconds)
        self.is_websocket = False
        self.hello: dict[str, Any] = {}
        try:
            self.is_websocket = self._stream.peek(4) == b"GET "
            self._channel = _WebSocket(self._stream, token) if self.is_websocket else _Lines(self._stream)
            hello = _read(self._channel)
            if not _same(hello.get("token"), token) and not (
                self.is_websocket and hello.get("token") in (None, "")
            ):
                raise BadMessage('"token" in hello is not the value of PLAYTESTER_TOKEN')
        except (BadMessage, ConnectionLost, NoAnswer) as error:
            if isinstance(error, BadMessage):
                self.refuse(str(error))
            self.close()
            raise
        self.hello = hello

    def refuse(self, why: str) -> None:
        with contextlib.suppress(ConnectionLost):
            if channel := getattr(self, "_channel", None):
                channel.send(json.dumps({"op": "refused", "error": why}))

    def ask(self, request: Mapping[str, Any], seconds: float) -> dict[str, Any]:
        self._stream.deadline = time.monotonic() + seconds
        self._channel.send(json.dumps(request, ensure_ascii=False))
        late: object = None
        while True:
            try:
                answer = _read(self._channel)
            except NoAnswer:
                if late is None:
                    raise
                raise BadMessage(f'the answer to request {request["id"]} has "id": {late}') from None
            if answer.get("id") != request["id"]:
                if isinstance(answer.get("id"), int | float) and answer["id"] < request["id"]:
                    late = answer["id"]
                    continue
                raise BadMessage(
                    f'the answer to request {request["id"]} has "id": {json.dumps(answer.get("id"))}'
                )
            if answer.get("busy") is True and "ok" not in answer:
                self._stream.deadline = time.monotonic() + seconds
                continue
            return answer

    def close(self) -> None:
        self._stream.close()


class Listener:
    """A port on this machine where one game may connect. The token keeps every other program out."""

    def __init__(self, hello_seconds: float = HELLO_SECONDS) -> None:
        self._hello_seconds = hello_seconds
        self._silent: set[socket.socket] = set()
        self._gave_up = False  # on a program that connected and stayed silent
        self.token = secrets.token_urlsafe(24)
        self._server = socket.create_server(("127.0.0.1", 0))
        self.address = f"127.0.0.1:{self._server.getsockname()[1]}"
        self.turned_away: list[str] = []
        self._arrived: queue.Queue[Connection] = queue.Queue()
        threading.Thread(target=self._accept, daemon=True, name="playtester-listener").start()

    @property
    def environment(self) -> dict[str, str]:
        return {"PLAYTESTER_ADDRESS": self.address, "PLAYTESTER_TOKEN": self.token}

    @property
    def has_silent(self) -> bool:
        """Whether a program is connected that has not said hello yet."""
        return self._gave_up or bool(self._silent)

    def _accept(self) -> None:
        while True:
            try:
                raw, _ = self._server.accept()
            except OSError:
                return
            # each in its own thread: a browser opens spare connections that never say anything
            threading.Thread(target=self._greet, args=(raw,), daemon=True, name="playtester-hello").start()

    def _greet(self, raw: socket.socket) -> None:
        self._silent.add(raw)
        try:
            connection = Connection(raw, self.token, self._hello_seconds)
            # Before anybody can have it: `close` ends the silent ones, and this one is in use from here on.
            self._silent.discard(raw)
            self._arrived.put(connection)
        except BadMessage as error:
            self.turned_away.append(str(error))
        except NoAnswer:
            self._gave_up = True
        except ConnectionLost:
            pass
        finally:
            self._silent.discard(raw)

    def wait(self, seconds: float, given_up: Callable[[], bool] = lambda: False) -> Connection | None:
        """The next game that says hello. None after so many seconds, or as soon as `given_up` says so."""
        deadline = time.monotonic() + seconds
        while (left := deadline - time.monotonic()) > 0:
            with contextlib.suppress(queue.Empty):
                return self._arrived.get(timeout=min(0.1, left))
            if given_up():
                # it may have said hello just before it ended
                with contextlib.suppress(queue.Empty):
                    return self._arrived.get(timeout=0.2)
                return None
        return None

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._server.shutdown(socket.SHUT_RDWR)
        self._server.close()
        for raw in list(self._silent):
            with contextlib.suppress(OSError):
                raw.shutdown(socket.SHUT_RDWR)
        while not self._arrived.empty():
            self._arrived.get_nowait().close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
