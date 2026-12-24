"""Talks to a Chrome, Edge or Chromium that is on this machine, over the DevTools protocol. Standard library
only."""

from __future__ import annotations

import base64
import contextlib
import json
import os
import queue
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .tree import end_tree

if sys.platform == "win32":
    from ..programs import hold

Json = dict[str, Any]

_START_SECONDS = 30.0  # until the browser has opened its port
_ANSWER_SECONDS = 10.0  # for its first answer there
_LONGEST_HEAD = 10_000  # bytes

# The packages of Google and Microsoft come first: they bring the permission for their sandbox, which Ubuntu
# 24.04 and later ask for. A Chromium that was only unpacked does not have it, and then ends at once.
_NAMES = (
    *("google-chrome", "google-chrome-stable", "chrome", "microsoft-edge", "microsoft-edge-stable", "msedge"),
    *("chromium", "chromium-browser", "brave-browser"),
)
_MAC = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)
_WINDOWS = (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")


class DevtoolsError(Exception):
    """The browser refused a command."""


class BrowserGone(Exception):
    """The browser has ended, or does not answer any more."""


def browsers() -> list[str]:
    """Every browser that could be used, the best first. $PLAYTESTER_BROWSER is the only one if it is set."""
    chosen = os.environ.get("PLAYTESTER_BROWSER")
    if chosen:
        path = shutil.which(chosen)
        return [path] if path else []
    places = [Path(path) for path in _MAC] if sys.platform == "darwin" else []
    if sys.platform == "win32":
        roots = [os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        places = [Path(root) / path for root in roots if root for path in _WINDOWS]
    # Where Playwright and its container images keep theirs.
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache/ms-playwright")
    if sys.platform.startswith("linux") and cache.is_dir():
        places += sorted(cache.glob("chromium-*/chrome-linux*/chrome"), reverse=True)
    found = [path for path in map(shutil.which, _NAMES) if path]
    return list(dict.fromkeys(found + [str(path) for path in places if path.is_file()]))


def find_browser() -> str | None:
    """The browser to use, or nothing."""
    return next(iter(browsers()), None)


class _Pipe:
    """Messages over two file descriptors, each ended by a zero byte. No other program can listen in."""

    def __init__(self, command: list[str], log: int) -> None:
        to_browser, self._out = os.pipe()
        self._in, from_browser = os.pipe()
        self._rest = b""
        # The browser reads from 3 and writes to 4. This puts them there, whatever numbers we were given.
        shuffle = (
            "import os, sys; a, b = (os.dup(os.dup(os.dup(int(n)))) for n in sys.argv[1:3]); "
            "os.dup2(a, 3); os.dup2(b, 4); os.execv(sys.argv[3], sys.argv[3:])"
        )
        try:
            self.process = subprocess.Popen(
                [
                    *(sys.executable, "-I", "-c", shuffle, str(to_browser), str(from_browser)),
                    *command,
                    "--remote-debugging-pipe",
                ],
                pass_fds=[to_browser, from_browser],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        except BaseException:
            self.close()
            raise
        finally:
            os.close(to_browser)
            os.close(from_browser)

    def open(self) -> None:
        """Nothing to do: the pipe is there from the beginning."""

    def send(self, text: str) -> None:
        data = text.encode() + b"\0"
        while data:
            data = data[os.write(self._out, data) :]

    def receive(self) -> str | None:
        parts = [self._rest]
        while b"\0" not in parts[-1]:
            data = os.read(self._in, 1 << 20)
            if not data:
                return None
            parts.append(data)
        message, _, self._rest = b"".join(parts).partition(b"\0")
        return message.decode()

    def close(self) -> None:
        for end in (self._out, self._in):
            os.close(end)


class _WebSocket:
    """The same messages over a WebSocket, for Windows, where a program cannot be given extra file
    descriptors."""

    def __init__(self, command: list[str], log: int, profile: Path) -> None:
        self._note = profile / "DevToolsActivePort"
        self._rest = b""
        self._socket = socket.socket()
        self.process = subprocess.Popen(
            [*command, "--remote-debugging-port=0"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        if sys.platform == "win32":
            hold(self.process)

    def open(self) -> None:
        """Finds the browser's port and shakes hands. The caller ends the browser if this fails."""
        note, end = self._note, time.monotonic() + _START_SECONDS
        while not (note.exists() and len(note.read_text().splitlines()) == 2):
            if self.process.poll() is not None or time.monotonic() > end:
                raise BrowserGone("The browser did not open its debugging port.")
            time.sleep(0.05)
        port, path = note.read_text().splitlines()
        self._socket.settimeout(_ANSWER_SECONDS)
        self._socket.connect(("127.0.0.1", int(port)))
        key = base64.b64encode(os.urandom(16)).decode()
        self._socket.sendall(
            f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
        )
        head, end = b"", time.monotonic() + _ANSWER_SECONDS
        while not head.endswith(b"\r\n\r\n"):
            if time.monotonic() > end or len(head) > _LONGEST_HEAD:
                raise BrowserGone("The browser did not finish its first answer.")
            head += self._read(1)
        if b" 101 " not in head.partition(b"\r\n")[0]:
            raise BrowserGone("The browser refused the debugging connection.")
        self._socket.settimeout(None)

    def _read(self, count: int) -> bytes:
        """Exactly so many bytes. Not with `makefile`: to close that waits for a read that is under way, and
        on Windows nothing ends such a read."""
        parts, missing = [self._rest], count - len(self._rest)
        while missing > 0:
            data = self._socket.recv(1 << 18)
            if not data:
                raise ConnectionError("The browser has closed the connection.")
            parts.append(data)
            missing -= len(data)
        whole = b"".join(parts)
        self._rest = whole[count:]
        return whole[:count]

    def send(self, text: str) -> None:
        data, mask = text.encode(), os.urandom(4)
        size = len(data)
        if size < 126:
            head = struct.pack(">BB", 0x81, 0x80 | size)
        elif size < 1 << 16:
            head = struct.pack(">BBH", 0x81, 0x80 | 126, size)
        else:
            head = struct.pack(">BBQ", 0x81, 0x80 | 127, size)
        number = int.from_bytes(data, "big") ^ int.from_bytes((mask * (size // 4 + 1))[:size], "big")
        self._socket.sendall(head + mask + number.to_bytes(size, "big"))

    def receive(self) -> str | None:
        parts = []
        while True:
            head = self._read(2)
            size = head[1] & 0x7F
            if size == 126:
                (size,) = struct.unpack(">H", self._read(2))
            elif size == 127:
                (size,) = struct.unpack(">Q", self._read(8))
            data = self._read(size)
            if head[0] & 0x0F == 8:
                return None
            if head[0] & 0x0F in (0, 1):
                parts.append(data)
                if head[0] & 0x80:
                    return b"".join(parts).decode()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._socket.shutdown(socket.SHUT_RDWR)
        self._socket.close()


def _end_all(process: subprocess.Popen[bytes]) -> None:
    """Ends a browser and its helpers, also those that are left when the browser itself is gone already. They
    are found as its children, and by the group of processes that it began. Every wait in here has an end."""
    if sys.platform == "win32" or process.poll() is None:
        end_tree(process, seconds=1)
    if sys.platform != "win32":
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(2)


class Browser:
    """One browser without a window, with a profile of its own that is thrown away."""

    def __init__(
        self, path: str, on_event: Callable[[str, Json, str], None], *, websocket: bool | None = None
    ) -> None:
        self._on_event = on_event
        self._profile = Path(tempfile.mkdtemp(prefix="playtester-browser-"))
        self._answers: dict[int, queue.SimpleQueue[Json]] = {}
        self._number = 0
        self._lock = threading.Lock()
        self.gone = False
        command = [
            *(
                path,
                "--headless=new",
                f"--user-data-dir={self._profile}",
                "--no-first-run",
                "--no-default-browser-check",
            ),
            *("--mute-audio", "--autoplay-policy=no-user-gesture-required", "--hide-scrollbars"),
            *("--force-device-scale-factor=1", "--force-color-profile=srgb", "--enable-unsafe-swiftshader"),
            *("--no-startup-window", "--no-pings", "--disable-domain-reliability", "--disable-default-apps"),
            *(
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-sync",
                "--disable-extensions",
            ),
            *(
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
                "--disable-dev-shm-usage",
            ),
            *("--disable-backgrounding-occluded-windows", "--password-store=basic", "--use-mock-keychain"),
            *(
                "--disable-features=Translate,IsolateOrigins,site-per-process,MediaRouter,OptimizationHints,HttpsUpgrades",
                "--disable-site-isolation-trials",
            ),
        ]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.append("--no-sandbox")  # Chrome refuses to start as root with it
        if websocket is None:
            websocket = sys.platform == "win32"
        line: _Pipe | _WebSocket | None = None
        try:
            with (self._profile / "log.txt").open("wb") as log:
                if websocket:
                    line = _WebSocket(command, log.fileno(), self._profile)
                else:
                    line = _Pipe(command, log.fileno())
            self._line = line
            line.open()
            threading.Thread(target=self._listen, daemon=True).start()
            self.ask("Browser.getVersion", seconds=2 * _ANSWER_SECONDS)
        except BaseException as error:  # also a Ctrl+C: nothing may stay behind
            if line is not None:
                _end_all(line.process)
                line.close()
            words = self.log()
            shutil.rmtree(self._profile, ignore_errors=True)
            if isinstance(error, (BrowserGone, DevtoolsError, OSError, ValueError)):
                raise BrowserGone(f"{error}\n{words}".strip()) from error  # Its own words say why.
            raise

    def _listen(self) -> None:
        while True:
            try:
                text = self._line.receive()
                message = None if text is None else json.loads(text)
            except (OSError, ValueError):
                message = None
            if message is None:
                break
            if "id" in message:
                waiting = self._answers.pop(message["id"], None)
                if waiting is not None:
                    waiting.put(message)
            else:
                self._on_event(message["method"], message.get("params", {}), message.get("sessionId", ""))
        self.gone = True
        for waiting in list(self._answers.values()):
            waiting.put({"gone": True})

    def tell(self, method: str, params: Json | None = None, session: str = "") -> queue.SimpleQueue[Json]:
        """Send a command and do not wait. The answer comes through the queue."""
        answer: queue.SimpleQueue[Json] = queue.SimpleQueue()
        with self._lock:
            self._number += 1
            message: Json = {"id": self._number, "method": method, "params": params or {}}
            if session:
                message["sessionId"] = session
            self._answers[self._number] = answer
            try:
                self._line.send(json.dumps(message))
            except OSError as error:
                raise BrowserGone("The browser has ended.") from error
        if self.gone:
            answer.put({"gone": True})
        return answer

    def ask(self, method: str, params: Json | None = None, session: str = "", *, seconds: float = 20) -> Json:
        """Send a command and wait for its result."""
        return self.result(self.tell(method, params, session), method, seconds)

    @staticmethod
    def result(answer: queue.SimpleQueue[Json], method: str, seconds: float) -> Json:
        try:
            message = answer.get(timeout=seconds)
        except queue.Empty as error:
            raise TimeoutError(f"The browser did not answer {method} in {seconds:g} seconds.") from error
        if "gone" in message:
            raise BrowserGone("The browser has ended.")
        if "error" in message:
            raise DevtoolsError(f"{method}: {message['error'].get('message')}")
        result = message["result"]
        assert isinstance(result, dict)
        return result

    def log(self) -> str:
        """The reasons that the browser gave, if it did, and the end of what it printed."""
        try:
            text = (self._profile / "log.txt").read_text(errors="replace")
        except OSError:
            return ""
        reasons = [
            line[:500]
            for line in text.splitlines()
            if any(word in line for word in (":FATAL:", "sandbox", "ZygoteHostImpl"))
        ]
        return "\n".join([*reasons[:5], text[-1000:]])

    def close(self, *, politely: bool = True) -> None:
        process = self._line.process
        if sys.platform == "win32":
            # Asked to close, it takes many seconds on a busy machine, and its helpers go on using the
            # profile. There is nothing to save, so all of them end at once.
            end_tree(process)
        else:
            if not politely:
                process.kill()
            elif not self.gone:
                try:
                    self.tell("Browser.close")
                    process.wait(5)
                except (BrowserGone, subprocess.TimeoutExpired):
                    process.kill()
            process.wait()
        self._line.close()
        for _ in range(5):  # helpers of the browser may write for a moment longer
            shutil.rmtree(self._profile, ignore_errors=True)
            if not self._profile.exists():
                break
            time.sleep(0.2)
