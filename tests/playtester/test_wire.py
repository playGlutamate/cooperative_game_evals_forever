"""The connection between the tester and a game."""

from __future__ import annotations

import socket
import threading
import time

import pytest

from playtester.wire import ConnectionLost, _Socket


def test_a_closed_connection_is_noticed_where_the_system_does_not_wake_us():
    ours, theirs = socket.socketpair()
    stream = _Socket(ours, 30)
    # As on macOS now and then: only our own side is closed, and nothing wakes the thread that reads.
    threading.Timer(0.2, ours.close).start()
    began = time.monotonic()
    with pytest.raises(ConnectionLost):
        stream.exactly(1)
    assert time.monotonic() - began < 5
    theirs.close()
