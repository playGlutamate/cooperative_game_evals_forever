"""The connection to a browser on Windows, tried here without a browser."""

import socket
import threading

from playtester.screen.devtools import _WebSocket


def test_closing_does_not_wait_for_the_thread_that_listens() -> None:
    """The browser may be gone, or silent, and then nothing would ever come to end the wait."""
    ours, browser = socket.socketpair()
    line = _WebSocket.__new__(_WebSocket)
    line._socket, line._file = ours, ours.makefile("rb")
    listens = threading.Event()

    def listen() -> None:
        listens.set()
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
