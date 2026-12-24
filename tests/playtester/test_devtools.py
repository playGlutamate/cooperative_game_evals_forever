"""The connection to a browser, tried here without a browser."""

import contextlib
import os
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import pytest

from playtester.screen.devtools import Browser, BrowserGone, _WebSocket

# A browser that has a helper, as each has, and then goes wrong in one of several ways.
FALSE_BROWSER = """#!PYTHON
import os, pathlib, socket, subprocess, sys, time
helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
pathlib.Path("PIDS").write_text(f"{os.getpid()} {helper.pid}")
how = "HOW"
if how == "dies":
    sys.exit(1)
if how in ("refuses", "hangs up", "never ends", "is nonsense"):
    door = socket.create_server(("127.0.0.1", 0))
    profile = next(word.partition("=")[2] for word in sys.argv if word.startswith("--user-data-dir="))
    note = f"{door.getsockname()[1]}\\n/devtools"
    pathlib.Path(profile, "DevToolsActivePort").write_text(note)
    line, _ = door.accept()
    line.recv(4096)
    if how == "refuses":
        line.sendall(b"HTTP/1.1 403 Forbidden\\r\\n\\r\\n")
    if how == "is nonsense":
        line.sendall(b"HTTP/1.1 101 Fine\\r\\n\\r\\n" + b"\\x81\\x05hello")
    if how == "hangs up":
        line.close()
    while how == "never ends":
        line.sendall(b"x")
        time.sleep(0.02)
time.sleep(60)
"""


def _lives(pid: int) -> bool:
    with contextlib.suppress(OSError, IndexError):  # one that has ended, and that nobody has asked about yet
        if Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] == "Z":
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.skipif(sys.platform == "win32", reason="the false browser is a script that starts by itself")
@pytest.mark.parametrize(
    ("how", "websocket"),
    [
        *(("refuses", True), ("hangs up", True), ("never ends", True), ("is nonsense", True), ("dies", True)),
        *(("says nothing", False), ("dies", False)),
    ],
)
def test_nothing_stays_of_a_browser_that_does_not_start(tmp_path, monkeypatch, how, websocket) -> None:
    monkeypatch.setattr("playtester.screen.devtools._ANSWER_SECONDS", 0.5, raising=False)
    pids, program = tmp_path / "pids", tmp_path / "browser"
    script = FALSE_BROWSER.replace("PYTHON", sys.executable).replace("PIDS", str(pids)).replace("HOW", how)
    program.write_text(script, encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    began = time.monotonic()
    with pytest.raises(BrowserGone):
        Browser(str(program), lambda *_: None, websocket=websocket)
    assert time.monotonic() - began < 15
    ours = [int(pid) for pid in pids.read_text().split()]
    end = time.monotonic() + 3
    while any(map(_lives, ours)) and time.monotonic() < end:
        time.sleep(0.05)
    left = [pid for pid in ours if _lives(pid)]
    for pid in left:
        os.kill(pid, 9)
    assert left == []
    assert list(tmp_path.glob("playtester-browser-*")) == []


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
