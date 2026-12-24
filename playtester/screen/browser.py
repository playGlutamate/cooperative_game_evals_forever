"""A game on a web page that nobody changed, whose time stands still while the player thinks."""

from __future__ import annotations

import base64
import json
import queue
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any

from ..controls import BUTTONS
from .body import Body, CannotStart, Ended, Pad
from .devtools import Browser, BrowserGone, DevtoolsError, find_browser
from .files import FileServer
from .keys import KEYS
from .picture import JPEG_QUALITY, PngPicture
from .tree import end_tree

Json = dict[str, Any]

_FRAME = 1 / 60
_ANSWER = 30.0  # seconds that a page may need for one small piece of work before it counts as hanging
_HANGS = f"The page hangs: it has not answered for {_ANSWER:g} seconds. An endless loop?"
_REPEAT_AFTER, _REPEAT_EVERY = 0.5, 0.05  # seconds, as a keyboard does when a key is held
_CONTROLS = 'window[Symbol.for("playtester")]'
_MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 8, "right_alt": 1, "right_ctrl": 2, "right_shift": 8}
_BUTTON_BITS = {"left": 1, "right": 2, "middle": 4}
_MOST_PROBLEMS = 50


@cache
def _script(name: str) -> str:
    return Path(__file__).with_name(name).read_text(encoding="utf-8")


class Page(Body):
    engine = "web page"

    def __init__(
        self,
        url: str,
        *,
        server: Sequence[str] = (),
        folder: Path = Path(),
        size: tuple[int, int] = (1280, 720),
        stops: bool = True,
        start_seconds: float = 110,
        websocket: bool | None = None,
    ) -> None:
        """`url` is an address, or an HTML file or a folder with an index.html, which is then served from
        here. `server` is a command that must run for the address to work."""
        self._url, self._server_command, self._folder, self._size = url, list(server), folder, size
        self._stops, self._start_seconds, self._websocket = stops, start_seconds, websocket
        self.has_gamepad = stops  # it is part of the script that holds the clock
        self._files: FileServer | None = None
        self._server: subprocess.Popen[bytes] | None = None
        self._browser: Browser | None = None
        self._context = self._target = self._session = ""
        self._worlds: dict[int, str] = {}
        self._lock = threading.Lock()
        self._loaded = threading.Event()
        self._crashed = False
        self._hangs = False
        self._news: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._problems: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._told = 0
        self._passed = 0.0
        self._step = 1  # sixtieths of a second of game time for each picture
        self._cost = _FRAME  # real seconds for each picture, lately
        self._mouse = (size[0] // 2, size[1] // 2)
        self._buttons: set[str] = set()
        self._held: dict[str, float] = {}

    # ---- start and end ----

    def start(self) -> None:
        try:
            self._start()
        except (BrowserGone, DevtoolsError, TimeoutError) as error:
            log = self._browser.log() if self._browser else ""
            raise CannotStart(f"The page could not be opened: {error}\n{log}".strip()) from error

    def _start(self) -> None:
        url = self._address()
        self._start_server(url)
        if self._browser is None:
            path = find_browser()
            if path is None:
                raise CannotStart(
                    "No browser was found. Install Chrome, Edge or Chromium, or put the path of one into "
                    "PLAYTESTER_BROWSER."
                )
            self._browser = Browser(path, self._on_event, websocket=self._websocket)
            self._ask_browser("Target.setDiscoverTargets", {"discover": True})
        elif self._context:
            self._ask_browser("Target.disposeBrowserContext", {"browserContextId": self._context})
        self._begin_anew()
        # A context of its own has no cookies and no saved games: a new player.
        self._context = self._ask_browser("Target.createBrowserContext")["browserContextId"]
        page = {"url": "about:blank", "browserContextId": self._context}
        self._target = self._ask_browser("Target.createTarget", page)["targetId"]
        attached = self._ask_browser("Target.attachToTarget", {"targetId": self._target, "flatten": True})
        self._session = attached["sessionId"]
        width, height = self._size
        for method in ("Page.enable", "Runtime.enable", "Log.enable", "Inspector.enable", "Animation.enable"):
            self._ask(method)
        self._ask(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False},
        )
        self._ask("Emulation.setFocusEmulationEnabled", {"enabled": True})
        if self._stops:
            self._ask("Page.addScriptToEvaluateOnNewDocument", {"source": _script("clock.js")})
        self._ask("Page.addScriptToEvaluateOnNewDocument", {"source": _script("words.js")})
        self._ask("Page.addScriptToEvaluateOnNewDocument", {"source": _script("page.js")})
        self._loaded.clear()
        began = time.monotonic()
        failure = self._ask("Page.navigate", {"url": url}, seconds=self._start_seconds).get("errorText")
        if failure:
            raise CannotStart(f"The page {url} cannot be opened: {failure}")
        while not self._loaded.wait(0.1) and time.monotonic() - began < self._start_seconds / 2:
            self._check()
        self._wait_for_picture()
        self._passed = time.monotonic() - began

    def _begin_anew(self) -> None:
        with self._lock:
            self._worlds.clear()
        self._crashed = False
        self._told = 0
        self._buttons.clear()
        self._held.clear()
        self._mouse = (self._size[0] // 2, self._size[1] // 2)
        for old in (self._news, self._problems):
            while not old.empty():
                old.get()

    def _address(self) -> str:
        """The address to open. A file of the game is served over HTTP, since browsers refuse much to pages
        from a disk."""
        parts = urllib.parse.urlsplit(self._url)
        if parts.scheme in ("http", "https", "data"):
            return self._url
        path = (
            Path(urllib.request.url2pathname(parts.path))
            if parts.scheme == "file"
            else self._folder / self._url
        )
        page = path / "index.html" if path.is_dir() else path
        if not page.is_file():
            raise CannotStart(f"There is no page at {page}.")
        if self._files is None:
            # The folder of the project if the page is in it: the page may load things from above it.
            page = page.resolve()
            root = self._folder.resolve() if page.is_relative_to(self._folder.resolve()) else page.parent
            self._files, self._page_path = FileServer(root), page.relative_to(root).as_posix()
        return f"{self._files.address}/{urllib.parse.quote(self._page_path)}"

    def _start_server(self, url: str) -> None:
        if not self._server_command:
            return
        self._stop_server()
        try:
            self._server = subprocess.Popen(self._server_command, cwd=self._folder, stdin=subprocess.DEVNULL)
        except OSError as error:
            raise CannotStart(f"The page's server cannot be started: {error}") from error
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        end = time.monotonic() + self._start_seconds / 2
        while time.monotonic() < end:
            if self._server.poll() is not None:
                raise CannotStart(f"The page's server has ended with exit code {self._server.returncode}.")
            try:
                direct.open(url, timeout=5).close()
                return
            except urllib.error.HTTPError:
                return  # It answers. What it says about this page is seen in the browser.
            except OSError:
                time.sleep(0.1)
        raise CannotStart(f"The page's server did not answer at {url}.")

    def _stop_server(self) -> None:
        if self._server is not None:
            end_tree(self._server)
            self._server = None

    def _wait_for_picture(self) -> None:
        """Until the page has shown something and stands still for a second, or has moved for three."""
        blank_until = time.monotonic() + min(20.0, self._start_seconds / 4)
        last, still, seen = self.quick_shot(), 0, 0
        while seen < 15 and still < 5:
            time.sleep(0.2)
            self._check()
            now = self.quick_shot()
            if now.is_blank() and time.monotonic() < blank_until:
                last = now
                continue
            seen += 1
            still = still + 1 if now.changed(last) < 0.002 else 0
            last = now

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close(politely=not self._hangs)
            self._browser = None
        self._stop_server()
        if self._files is not None:
            self._files.close()
            self._files = None

    # ---- talking to the browser ----

    def _ask_browser(self, method: str, params: Json | None = None) -> Json:
        assert self._browser is not None
        return self._browser.ask(method, params)

    def _ask(self, method: str, params: Json | None = None, *, seconds: float | None = None) -> Json:
        assert self._browser is not None
        return self._browser.ask(method, params, self._session, seconds=seconds or _ANSWER)

    def _check(self) -> None:
        assert self._browser is not None
        if self._crashed:
            raise Ended("The page has crashed. The browser may have run out of memory.", 1)
        if self._browser.gone:
            raise Ended("The browser has ended.", 1)
        if self._server is not None and self._server.poll() is not None:
            code = self._server.returncode
            raise Ended(f"The page's server has ended with exit code {code}.", code or 1)

    def _guarded(self, method: str, params: Json | None = None) -> Json:
        """A command while the game is running. If it is not answered, the game is broken."""
        try:
            return self._ask(method, params)
        except TimeoutError as error:
            self._check()
            self._hangs = True
            raise Ended(_HANGS, 1) from error
        except BrowserGone as error:
            self._crashed = True
            raise Ended("The browser has ended.", 1) from error
        except DevtoolsError:
            self._check()
            raise

    def _everywhere(self, code: str) -> None:
        """Run a line of JavaScript in the page and in all pages within it at once, and wait for all."""
        assert self._browser is not None
        with self._lock:
            worlds = list(self._worlds)
        self._check()
        method, waiting = "Runtime.evaluate", []
        for world in worlds:
            what = {"expression": code, "contextId": world, "awaitPromise": True, "returnByValue": True}
            waiting.append(self._browser.tell(method, what, self._session))
        end = time.monotonic() + _ANSWER
        for answer in waiting:
            try:
                Browser.result(answer, method, max(0.1, end - time.monotonic()))
            except DevtoolsError:
                continue  # The page has moved on to another one in the meantime.
            except BrowserGone as error:
                raise Ended("The browser has ended.", 1) from error
            except TimeoutError as error:
                self._check()
                self._hangs = True
                raise Ended(_HANGS, 1) from error
        self._check()

    def _on_event(self, method: str, params: Json, session: str) -> None:
        """Called by the thread that listens to the browser, so it must not wait for an answer."""
        if method == "Target.targetCreated":
            self._on_new_target(params["targetInfo"])
        elif method == "Target.targetCrashed" and params.get("targetId") == self._target:
            self._crashed = True
        if session != self._session or not session:
            return
        if method == "Runtime.executionContextCreated":
            context = params["context"]
            if context.get("auxData", {}).get("isDefault"):
                with self._lock:
                    self._worlds[context["id"]] = context["origin"]
        elif method == "Runtime.executionContextDestroyed":
            with self._lock:
                self._worlds.pop(params["executionContextId"], None)
        elif method == "Runtime.executionContextsCleared":
            with self._lock:
                self._worlds.clear()
        elif method == "Page.loadEventFired":
            self._loaded.set()
        elif method == "Inspector.targetCrashed":
            self._crashed = True
        elif method == "Page.javascriptDialogOpening":
            self._news.put(f"The page said in a box: {params['message']!r}. It was answered with OK.")
            assert self._browser is not None
            answer = {"accept": True, "promptText": params.get("defaultPrompt", "")}
            self._browser.tell("Page.handleJavaScriptDialog", answer, session)
        else:
            self._on_trouble(method, params)

    def _on_new_target(self, target: Json) -> None:
        if (
            target.get("type") == "page"
            and target.get("openerId") == self._target
            and self._browser is not None
        ):
            self._news.put(f"The game opened another page, which was closed again: {target.get('url')}")
            self._browser.tell("Target.closeTarget", {"targetId": target["targetId"]})

    def _on_trouble(self, method: str, params: Json) -> None:
        text = ""
        if method == "Runtime.exceptionThrown":
            details = params["exceptionDetails"]
            about = details.get("exception", {}).get("description") or details.get("text", "")
            text = f"Uncaught error: {about}"
        elif method == "Runtime.consoleAPICalled" and params.get("type") in ("error", "assert"):
            text = "console.error: " + " ".join(
                str(one.get("value", one.get("description", ""))) for one in params.get("args", [])
            )
        elif method == "Log.entryAdded" and params["entry"].get("level") == "error":
            text = f"{params['entry'].get('text')} {params['entry'].get('url', '')}".strip()
        if text and "/favicon.ico" not in text and self._told < _MOST_PROBLEMS:
            self._told += 1
            self._problems.put(text[:2000])

    # ---- time ----

    def freeze(self) -> None:
        if self._stops:
            self._everywhere(f"{_CONTROLS}?.hold()")
            self._ask("Animation.setPlaybackRate", {"playbackRate": 0})

    def thaw(self) -> None:
        if self._stops:
            self._ask("Animation.setPlaybackRate", {"playbackRate": 1})
            self._everywhere(f"{_CONTROLS}?.thaw()")

    def time(self) -> float:
        return self._passed

    def run(self, seconds: float) -> None:
        end = self._passed + max(seconds, _FRAME) - 1e-6
        while self._passed < end:
            # A few pictures at a time: then a page that is only slow is not taken for one that hangs.
            length = min(end + 1e-6 - self._passed, 6 * self._step * _FRAME)
            if self._held:
                # A held key repeats itself, and some games rely on it.
                until = min(self._held.values()) - self._passed
                if until <= 1e-6:
                    self._repeat()
                    until = _REPEAT_EVERY
                length = min(length, until)
            pictures = max(1, round(length / _FRAME / self._step))
            if self._stops:
                step = self._step * _FRAME * 1000
                began = time.monotonic()
                self._everywhere(f"{_CONTROLS}?.run({(pictures - 0.5) * step}, {step})")
                self._measure((time.monotonic() - began) / pictures)
            else:
                time.sleep(pictures * _FRAME)
                self._check()
            self._passed += pictures * _FRAME * self._step

    def _measure(self, cost: float) -> None:
        """A machine that needs long for a picture gets fewer of them for each second of game time, but at
        least 20."""
        self._cost += (cost - self._cost) * 0.3
        self._step = 1 if self._cost < 0.05 else 2 if self._cost < 0.1 else 3

    def measures(self) -> dict[str, float]:
        if not self._stops:
            return {}
        return {
            "frames_per_second": round(60 / self._step, 1),
            "clock_speed": round(min(1.0, self._step * _FRAME / max(self._cost, 1e-3)), 2),
        }

    def notice(self) -> str:
        if self._cost < 0.4:
            return ""
        return (
            "This machine needs long to draw this game, so every action takes a while. The game does not "
            "notice. (Its maker: a smaller `size` in playtester.toml, or a graphics card, makes it quicker.)"
        )

    def _repeat(self) -> None:
        name = list(self._held)[-1]  # only the last key that was pressed repeats
        for other in list(self._held)[:-1]:
            self._held[other] = float("inf")
        self._held[name] = self._passed + _REPEAT_EVERY
        self._dispatch_key(name, "keyDown", repeat=True)

    # ---- eyes ----

    @property
    def size(self) -> tuple[int, int]:
        return self._size

    def shot(self) -> PngPicture:
        png = self._capture({"format": "png"})
        return PngPicture(png, self._capture({"format": "jpeg", "quality": JPEG_QUALITY}))

    def quick_shot(self) -> PngPicture:
        return PngPicture(self._capture({"format": "png", "optimizeForSpeed": True}))

    def _capture(self, how: Json) -> bytes:
        return base64.b64decode(self._guarded("Page.captureScreenshot", how)["data"])

    # ---- what the page says itself ----

    def _voices(self, name: str, call: str) -> Iterator[Json]:
        """The answers of the page and of the pages within it."""
        with self._lock:
            worlds = list(self._worlds)
        for world in worlds:
            code = f'window[Symbol.for("playtester.{name}")]?.{call}'
            what = {"expression": code, "contextId": world, "awaitPromise": True, "returnByValue": True}
            try:
                answer = self._guarded("Runtime.evaluate", what).get("result", {}).get("value")
            except DevtoolsError:
                continue  # The page has moved on to another one in the meantime.
            if isinstance(answer, dict):
                yield answer

    def _words(self, call: str) -> Json:
        """The answer of the page, or of the page within it, that has called `connect`."""
        return next(self._voices("words", call), {})

    def about(self) -> Json:
        return self._words("about()")

    def look(self) -> Json:
        """What the game says itself comes first. What stands on the page is read where it says no text."""
        said = self._words("look()")
        shown = list(self._voices("page", "look()"))
        texts = [str(said.get("text") or "") or "\n".join(one["text"] for one in shown if one["text"])]
        for one in shown:
            if one["status"] != "playing" and said.get("status", "playing") == "playing":
                said["status"] = one["status"]
                texts.append(one["ending"])
        said["text"] = "\n".join(filter(None, texts))
        said["events"] = [*(said.get("events") or ()), *(event for one in shown for event in one["events"])]
        three = next((one["three"] for one in shown if one.get("three")), None)
        if three and isinstance(said.get("state") or {}, dict):
            said["state"] = {"three": three, **(said.get("state") or {})}
        return said

    def act(self, name: str, arguments: Json) -> dict[str, str]:
        return self._words(f"act({json.dumps(name)}, {json.dumps(arguments)})")

    def acted(self) -> dict[str, str] | None:
        found = self._words("acted()")
        return None if found.get("pending") else found

    def title(self) -> str:
        found = self._guarded("Runtime.evaluate", {"expression": "document.title", "returnByValue": True})
        return str(found.get("result", {}).get("value") or "").strip()

    def news(self) -> list[str]:
        return _emptied(self._news)

    def problems(self) -> list[str]:
        return _emptied(self._problems)

    # ---- hands ----

    def _dispatch_key(self, name: str, kind: str, *, repeat: bool = False) -> None:
        _, key, code, number = KEYS[name]
        modifiers = 0
        for held in self._held:
            modifiers |= _MODIFIERS.get(held, 0)
        event: Json = {
            "type": kind,
            "key": key,
            "code": code,
            "windowsVirtualKeyCode": number,
            "modifiers": modifiers,
            "autoRepeat": repeat,
            "location": 2 if name.startswith("right_") else 1 if name in _MODIFIERS else 0,
        }
        text = "\r" if name == "enter" else key if len(key) == 1 else ""
        if text and kind == "keyDown" and not modifiers & 3:
            text = text.upper() if modifiers & 8 else text
            event |= {"text": text, "key": key.upper() if modifiers & 8 else key}
        self._guarded("Input.dispatchKeyEvent", event)

    def key(self, name: str, *, down: bool) -> None:
        if down:
            self._held.pop(name, None)
            self._held[name] = self._passed + _REPEAT_AFTER
            self._dispatch_key(name, "keyDown")
        else:
            self._held.pop(name, None)
            self._dispatch_key(name, "keyUp")

    def character(self, letter: str, *, down: bool) -> None:
        letter = "\r" if letter == "\n" else letter
        name = {"\r": "enter", " ": "space"}.get(letter, letter.lower())
        _, key, code, number = KEYS.get(name, (0, letter, "", 0))
        event = {
            "type": "keyDown" if down else "keyUp",
            "key": letter if key != "Enter" else key,
            "code": code,
            "windowsVirtualKeyCode": number,
            "modifiers": 8 if letter.isupper() else 0,
        }
        self._guarded("Input.dispatchKeyEvent", event | ({"text": letter} if down else {}))

    def _dispatch_mouse(self, kind: str, **more: object) -> None:
        bits = sum(_BUTTON_BITS[button] for button in self._buttons)
        where = {"type": kind, "x": self._mouse[0], "y": self._mouse[1], "buttons": bits}
        self._guarded("Input.dispatchMouseEvent", {**where, **more})

    def move(self, x: int, y: int) -> None:
        self._mouse = (x, y)
        self._dispatch_mouse("mouseMoved", button=next(iter(self._buttons), "none"))

    def move_by(self, right: int, down: int) -> None:
        """A page that has caught the mouse reads how far it moved, not where it is. The place must stay
        within the page, so it only trembles, and the script says how far the mouse went."""
        if not self._stops:
            self.move(self._mouse[0] + right, self._mouse[1] + down)
            return
        self._everywhere(f"{_CONTROLS}?.push({right}, {down})")
        x, y = self._mouse
        self.move(x - 1 if x > self._size[0] // 2 else x + 1, y)
        self._everywhere(f"{_CONTROLS}?.push(0, 0)")

    def button(self, name: str, *, down: bool, clicks: int = 1) -> None:
        (self._buttons.add if down else self._buttons.discard)(name)
        self._dispatch_mouse("mousePressed" if down else "mouseReleased", button=name, clickCount=clicks)

    def wheel(self, right: int, down: int) -> None:
        self._dispatch_mouse("mouseWheel", deltaX=right * 100, deltaY=down * 100)

    def pad(self, state: Pad) -> None:
        # The names in BUTTONS have the order of the web's standard gamepad.
        buttons = [1.0 if name in state.buttons else 0.0 for name in BUTTONS]
        # On the web, a stick that is pushed up gives -1.
        axes = [state.left[0], -state.left[1], state.right[0], -state.right[1]]
        self._everywhere(f"{_CONTROLS}?.setPad({buttons}, {axes})")


def _emptied(messages: queue.SimpleQueue[str]) -> list[str]:
    found = []
    while not messages.empty():
        found.append(messages.get())
    return found
