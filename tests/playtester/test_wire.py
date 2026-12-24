"""The connection between the tester and a game."""

from __future__ import annotations

import socket
import threading
import time

import pytest

from playtester.wire import ConnectionLost, Listener, _Socket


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


def test_a_silent_program_is_called_silent_also_after_its_time_is_up():
    """The listener and the one that waits for it have the same limit, and either may be first."""
    with Listener(0.05) as listener:
        host, port = listener.address.split(":")
        with socket.create_connection((host, int(port))):
            assert listener.wait(0.5) is None
        assert listener.has_silent and not listener.turned_away
