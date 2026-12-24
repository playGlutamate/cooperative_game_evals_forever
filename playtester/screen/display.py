"""A virtual display (Xvfb) with a keyboard, a mouse and a picture of what is on it.

It talks to the X libraries through ctypes, so that the driver needs nothing but Python inside a container.
"""

from __future__ import annotations

import ctypes
import mmap
import os
import select
import shutil
import struct
import subprocess
import tempfile
from ctypes import POINTER, Structure, byref, c_char_p, c_int, c_long, c_short, c_uint, c_ulong, c_void_p
from pathlib import Path

from .keys import KEYSYMS
from .picture import Picture

BUTTONS = {"left": 1, "middle": 2, "right": 3}
WHEEL_UP, WHEEL_DOWN, WHEEL_LEFT, WHEEL_RIGHT = 4, 5, 6, 7

_VIEWABLE = 2
_REVERT_TO_POINTER_ROOT = 1
_DAMAGE_RAW_RECTANGLES = 0


class DisplayError(Exception):
    """The virtual display cannot be used. The message says how to fix it."""


class _WindowAttributes(Structure):
    _fields_ = [
        ("x", c_int),
        ("y", c_int),
        ("width", c_int),
        ("height", c_int),
        ("border_width", c_int),
        ("depth", c_int),
        ("visual", c_void_p),
        ("root", c_ulong),
        ("window_class", c_int),
        ("bit_gravity", c_int),
        ("win_gravity", c_int),
        ("backing_store", c_int),
        ("backing_planes", c_ulong),
        ("backing_pixel", c_ulong),
        ("save_under", c_int),
        ("colormap", c_ulong),
        ("map_installed", c_int),
        ("map_state", c_int),
        ("all_event_masks", c_long),
        ("your_event_mask", c_long),
        ("do_not_propagate_mask", c_long),
        ("override_redirect", c_int),
        ("screen", c_void_p),
    ]


class _DamageEvent(Structure):
    _fields_ = [
        ("type", c_int),
        ("serial", c_ulong),
        ("send_event", c_int),
        ("display", c_void_p),
        ("drawable", c_ulong),
        ("damage", c_ulong),
        ("level", c_int),
        ("more", c_int),
        ("timestamp", c_ulong),
        ("area", c_short * 4),
        ("geometry", c_short * 4),
    ]


_ERROR_HANDLER = ctypes.CFUNCTYPE(c_int, c_void_p, c_void_p)


def _ignore_error(_display: int, _event: int) -> int:
    """A window can vanish between two calls. Without this, the X library would end our program for it."""
    return 0


_ignore = _ERROR_HANDLER(_ignore_error)


def _library(name: str) -> ctypes.CDLL:
    try:
        return ctypes.CDLL(name)
    except OSError as error:
        raise DisplayError(
            f"{name} is missing. On Debian or Ubuntu: apt install xvfb libx11-6 libxtst6"
        ) from error


class Window:
    """A window of the program: where it is on the display, and how large."""

    def __init__(self, ident: int, x: int, y: int, width: int, height: int) -> None:
        self.ident, self.x, self.y, self.width, self.height = ident, x, y, width, height


class Display:
    """One Xvfb. `close` ends it."""

    def __init__(self, width: int, height: int) -> None:
        if shutil.which("Xvfb") is None:
            raise DisplayError("Xvfb is missing. On Debian or Ubuntu: apt install xvfb")
        self.width, self.height = width, height
        self._folder = Path(tempfile.mkdtemp(prefix="playtester-display-"))
        self._server, self.name = self._start_server()
        self._x = _library("libX11.so.6")
        self._test = _library("libXtst.so.6")
        self._declare()
        self._x.XSetErrorHandler(_ignore)
        self._display = self._x.XOpenDisplay(self.name.encode())
        if not self._display:
            raise DisplayError("Xvfb started, but does not accept a connection.")
        self._root = self._x.XDefaultRootWindow(self._display)
        self._screen_file = (self._folder / "Xvfb_screen0").open("rb")
        self._pixels = mmap.mmap(self._screen_file.fileno(), 0, access=mmap.ACCESS_READ)
        self._frames = 0
        self._held: dict[tuple[str, int], None] = {}
        self._watched: set[int] = set()
        self._damage, self._damage_event = self._start_damage()
        self._spare_key = 0
        self._find_spare_key()

    def _start_server(self) -> tuple[subprocess.Popen[bytes], str]:
        read, write = os.pipe()
        log = (self._folder / "log").open("wb")
        server = subprocess.Popen(
            [
                *("Xvfb", "-displayfd", str(write), "-screen", "0", f"{self.width}x{self.height}x24"),
                *("-fbdir", str(self._folder), "-nolisten", "tcp", "-noreset", "-ac"),
                *("+extension", "GLX", "+extension", "RANDR", "+render", "-dpi", "96"),
            ],
            pass_fds=[write],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        log.close()
        os.close(write)
        with os.fdopen(read) as answer:
            ready, _, _ = select.select([answer], [], [], 20)
            number = answer.readline().strip() if ready else ""
        if not number:
            server.kill()
            server.wait()
            text = (self._folder / "log").read_text(errors="replace")[-500:]
            raise DisplayError(f"Xvfb did not start: {text}")
        return server, f":{number}"

    def _declare(self) -> None:
        x, test = self._x, self._test
        x.XOpenDisplay.restype = c_void_p
        x.XOpenDisplay.argtypes = [c_char_p]
        x.XDefaultRootWindow.restype = c_ulong
        x.XKeysymToKeycode.restype = ctypes.c_ubyte
        x.XKeysymToKeycode.argtypes = [c_void_p, c_ulong]
        x.XKeycodeToKeysym.restype = c_ulong
        x.XKeycodeToKeysym.argtypes = [c_void_p, ctypes.c_ubyte, c_int]
        x.XChangeKeyboardMapping.argtypes = [c_void_p, c_int, c_int, POINTER(c_ulong), c_int]
        x.XQueryTree.argtypes = [
            c_void_p,
            c_ulong,
            POINTER(c_ulong),
            POINTER(c_ulong),
            POINTER(POINTER(c_ulong)),
            POINTER(c_uint),
        ]
        x.XGetWindowAttributes.argtypes = [c_void_p, c_ulong, POINTER(_WindowAttributes)]
        x.XMoveResizeWindow.argtypes = [c_void_p, c_ulong, c_int, c_int, c_uint, c_uint]
        x.XSetInputFocus.argtypes = [c_void_p, c_ulong, c_int, c_ulong]
        x.XGetInputFocus.argtypes = [c_void_p, POINTER(c_ulong), POINTER(c_int)]
        for function in (x.XDefaultRootWindow, x.XPending, x.XFlush, x.XCloseDisplay):
            function.argtypes = [c_void_p]
        x.XSync.argtypes = [c_void_p, c_int]
        x.XNextEvent.argtypes = [c_void_p, c_void_p]
        x.XFree.argtypes = [c_void_p]
        test.XTestFakeKeyEvent.argtypes = [c_void_p, c_uint, c_int, c_ulong]
        test.XTestFakeButtonEvent.argtypes = [c_void_p, c_uint, c_int, c_ulong]
        test.XTestFakeMotionEvent.argtypes = [c_void_p, c_int, c_int, c_int, c_ulong]
        test.XTestFakeRelativeMotionEvent.argtypes = [c_void_p, c_int, c_int, c_ulong]

    @property
    def pid(self) -> int:
        return self._server.pid

    # ---- the picture ----

    def picture(self, area: tuple[int, int, int, int] | None = None) -> Picture:
        """What is on the display now, or in one part of it (x, y, width, height)."""
        self._x.XSync(self._display, 0)
        header = struct.unpack(">25I", self._pixels[:100])
        header_size, width, height, line, colours = header[0], header[4], header[5], header[12], header[19]
        start = header_size + colours * 12
        x, y, w, h = area or (0, 0, width, height)
        rows = [
            self._pixels[start + row * line + x * 4 : start + row * line + (x + w) * 4]
            for row in range(y, y + h)
        ]
        return Picture(w, h, b"".join(rows))

    # ---- windows ----

    def windows(self) -> list[Window]:
        """The windows that can be seen, the lowest first."""
        root, parent, children, count = c_ulong(), c_ulong(), POINTER(c_ulong)(), c_uint()
        if not self._x.XQueryTree(
            self._display, self._root, byref(root), byref(parent), byref(children), byref(count)
        ):
            return []
        found = []
        for ident in children[: count.value]:
            about = _WindowAttributes()
            if not self._x.XGetWindowAttributes(self._display, ident, byref(about)):
                continue
            seen = about.map_state == _VIEWABLE and about.x < self.width and about.y < self.height
            if seen and about.width > 8 and about.height > 8:
                found.append(Window(ident, about.x, about.y, about.width, about.height))
        if children:
            self._x.XFree(children)
        return found

    def focus(self) -> Window | None:
        """Give the keyboard to the largest window, and to the upper one of two equals. There is no window
        manager to do it."""
        windows = self.windows()
        if not windows:
            return None
        windows = [self._fit(window) for window in windows]
        best = max(enumerate(windows), key=lambda item: (item[1].width * item[1].height, item[0]))[1]
        now, revert = c_ulong(), c_int()
        self._x.XGetInputFocus(self._display, byref(now), byref(revert))
        if now.value != best.ident:
            self._x.XSetInputFocus(self._display, best.ident, _REVERT_TO_POINTER_ROOT, 0)
        self._watch(best.ident)
        self._x.XSync(self._display, 0)
        return best

    def _fit(self, window: Window) -> Window:
        """Many games open a window of their own favourite size. One that is larger than the display would be
        cut off."""
        width, height = min(window.width, self.width), min(window.height, self.height)
        x, y = max(0, min(window.x, self.width - width)), max(0, min(window.y, self.height - height))
        if (x, y, width, height) != (window.x, window.y, window.width, window.height):
            self._x.XMoveResizeWindow(self._display, window.ident, x, y, width, height)
        return Window(window.ident, x, y, width, height)

    # ---- counting the pictures that the program draws ----

    def _start_damage(self) -> tuple[ctypes.CDLL | None, int]:
        try:
            damage = ctypes.CDLL("libXdamage.so.1")
        except OSError:
            return None, 0
        event, error = c_int(), c_int()
        damage.XDamageQueryExtension.argtypes = [c_void_p, POINTER(c_int), POINTER(c_int)]
        damage.XDamageCreate.argtypes = [c_void_p, c_ulong, c_int]
        damage.XDamageCreate.restype = c_ulong
        if not damage.XDamageQueryExtension(self._display, byref(event), byref(error)):
            return None, 0
        return damage, event.value

    @property
    def counts_frames(self) -> bool:
        return self._damage is not None

    def _watch(self, window: int) -> None:
        if self._damage is not None and window not in self._watched:
            self._damage.XDamageCreate(self._display, window, _DAMAGE_RAW_RECTANGLES)
            self._watched.add(window)

    def frames(self) -> int:
        """How many pictures the program has drawn so far. Drawing in several parts counts once for each
        moment."""
        room = ctypes.create_string_buffer(256)
        last = None
        while self._x.XPending(self._display):
            self._x.XNextEvent(self._display, room)
            event = ctypes.cast(room, POINTER(_DamageEvent)).contents
            if event.type == self._damage_event and event.timestamp != last:
                self._frames += 1
                last = event.timestamp
        return self._frames

    # ---- hands ----

    def _find_spare_key(self) -> None:
        for code in range(255, 8, -1):
            if self._x.XKeycodeToKeysym(self._display, code, 0) == 0:
                self._spare_key = code
                return

    def _keycode(self, keysym: int) -> tuple[int, bool]:
        """The key that makes this symbol, and whether shift must be held for it."""
        code = self._x.XKeysymToKeycode(self._display, keysym)
        if code:
            return code, self._x.XKeycodeToKeysym(self._display, code, 0) != keysym
        self._x.XChangeKeyboardMapping(self._display, self._spare_key, 1, (c_ulong * 1)(keysym), 1)
        self._x.XSync(self._display, 0)
        return self._spare_key, False

    def key(self, name: str, *, down: bool) -> None:
        code, _ = self._keycode(KEYSYMS[name])
        self._key(code, down=down)
        self._x.XFlush(self._display)

    def _key(self, code: int, *, down: bool) -> None:
        self._held.pop(("key", code), None)
        if down:
            self._held["key", code] = None
        self._test.XTestFakeKeyEvent(self._display, code, int(down), 0)

    def let_go(self) -> None:
        """Of every key and button, since the display outlives a program that crashed while they were held."""
        for kind, code in reversed(list(self._held)):
            if kind == "key":
                self._key(code, down=False)
            else:
                self.button(code, down=False)
        self._x.XSync(self._display, 0)

    def character(self, letter: str, *, down: bool) -> None:
        """Press or release what types this letter, shift included."""
        point = ord(letter)
        keysym = KEYSYMS["enter"] if letter == "\n" else point if point < 0x100 else 0x01000000 + point
        code, shift = self._keycode(keysym)
        shift_code, _ = self._keycode(KEYSYMS["shift"])
        if shift and down:
            self._key(shift_code, down=True)
        self._key(code, down=down)
        if shift and not down:
            self._key(shift_code, down=False)
        self._x.XFlush(self._display)

    def move(self, x: int, y: int) -> None:
        self._test.XTestFakeMotionEvent(self._display, -1, x, y, 0)
        self._x.XFlush(self._display)

    def move_by(self, right: int, down: int) -> None:
        self._test.XTestFakeRelativeMotionEvent(self._display, right, down, 0)
        self._x.XFlush(self._display)

    def button(self, number: int, *, down: bool) -> None:
        self._held.pop(("button", number), None)
        if down:
            self._held["button", number] = None
        self._test.XTestFakeButtonEvent(self._display, number, int(down), 0)
        self._x.XFlush(self._display)

    def close(self) -> None:
        if self._server.poll() is None:
            self._server.terminate()
            try:
                self._server.wait(5)
            except subprocess.TimeoutExpired:
                self._server.kill()
                self._server.wait()
        shutil.rmtree(self._folder, ignore_errors=True)
