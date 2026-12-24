"""The connection to a browser on Windows, tried here without a browser."""

import contextlib
import socket
import struct
import threading

from playtester.screen.devtools import _WebSocket


def test_closing_does_not_wait_for_the_thread_that_listens() -> None:
    """The browser may be gone, or silent, and then nothing would ever come to end the wait."""
    ours, browser = socket.socketpair()
    line = _WebSocket.__new__(_WebSocket)
    line._socket, line._rest = ours, b""
    listens = threading.Event()

    def listen() -> None:
        listens.set()
        with contextlib.suppress(OSError):
            line.receive()

    listener = threading.Thread(target=listen, daemon=True)
    listener.start()
    assert listens.wait(5)
    listener.join(0.3)  # until it waits in the read
    closer = threading.Thread(target=line.close, daemon=True)
    closer.start()
    closer.join(5)
    assert not closer.is_alive()
    browser.close()


def test_messages_arrive_whole_however_they_are_cut() -> None:
    ours, browser = socket.socketpair()
    line = _WebSocket.__new__(_WebSocket)
    line._socket, line._rest = ours, b""
    long = "ä" * 50_000
    data = long.encode()
    frames = b"\x81\x02{}" + b"\x01\x01[" + b"\x80\x01]" + struct.pack(">BBQ", 0x81, 127, len(data)) + data

    def send() -> None:
        for start in range(0, len(frames), 9_999):
            browser.sendall(frames[start : start + 9_999])
        browser.sendall(b"\x88\x00")

    sender = threading.Thread(target=send, daemon=True)
    sender.start()
    assert [line.receive() for _ in range(4)] == ["{}", "[]", long, None]
    sender.join(5)
    line.close()
    browser.close()
