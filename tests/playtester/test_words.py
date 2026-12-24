"""What is started, and what is said when it does not start."""

from __future__ import annotations

import socket
import threading
import time
import traceback

import pytest

from playtester.game import GameNotStarted
from playtester.screen import words
from playtester.wire import ConnectionLost, _Socket


def test_on_windows_a_short_name_becomes_the_whole_name_of_its_script(monkeypatch):
    places = {"npm": r"C:\node\npm.CMD", "node": r"C:\node\node.EXE"}
    monkeypatch.setattr(words.shutil, "which", lambda name, path=None: places.get(name))
    monkeypatch.setattr(words.sys, "platform", "win32")
    assert words.startable(["npm", "run", "dev"]) == [r"C:\node\npm.CMD", "run", "dev"]
    assert words.startable(["node", "server.js"]) == ["node", "server.js"]
    assert words.startable(["gone"]) == ["gone"]
    monkeypatch.setattr(words.sys, "platform", "linux")
    assert words.startable(["npm", "run", "dev"]) == ["npm", "run", "dev"]


def test_the_last_lines_of_a_game_stand_below_the_error():
    error = GameNotStarted("The game ended.", log="one\nport 80 is taken\n")
    assert str(error) == "The game ended."
    assert "port 80 is taken" in "".join(traceback.format_exception(error))


def test_a_closed_connection_is_noticed_where_the_system_does_not_wake_us():
    ours, theirs = socket.socketpair()
    stream = _Socket(ours)
    # As on macOS now and then: only our own side is closed, and nothing wakes the thread that reads.
    threading.Timer(0.2, ours.close).start()
    began = time.monotonic()
    with pytest.raises(ConnectionLost):
        stream.exactly(1)
    assert time.monotonic() - began < 5
    theirs.close()
