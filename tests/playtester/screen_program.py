"""A little game for the tests of the screen driver: a real program with a window, made with libX11 alone.

A square runs to the right, 100 pixels a second. The keys: `j` paints the ground red while it is held, `c`
crashes, `q` ends the game well, `h` hangs. A click puts a green square there. It prints the keys it sees.
"""

import ctypes
import os
import signal
import sys
import time
from ctypes import c_char_p, c_int, c_long, c_uint, c_ulong, c_void_p

x = ctypes.CDLL("libX11.so.6")
x.XOpenDisplay.restype = c_void_p
x.XOpenDisplay.argtypes = [c_char_p]
x.XDefaultRootWindow.restype = c_ulong
x.XDefaultRootWindow.argtypes = [c_void_p]
x.XCreateSimpleWindow.restype = c_ulong
x.XCreateSimpleWindow.argtypes = [c_void_p, c_ulong, c_int, c_int, c_uint, c_uint, c_uint, c_ulong, c_ulong]
x.XSelectInput.argtypes = [c_void_p, c_ulong, c_long]
x.XMapWindow.argtypes = [c_void_p, c_ulong]
x.XCreateGC.restype = c_void_p
x.XCreateGC.argtypes = [c_void_p, c_ulong, c_ulong, c_void_p]
x.XSetForeground.argtypes = [c_void_p, c_void_p, c_ulong]
x.XFillRectangle.argtypes = [c_void_p, c_ulong, c_void_p, c_int, c_int, c_uint, c_uint]
x.XPending.argtypes = x.XFlush.argtypes = [c_void_p]
x.XNextEvent.argtypes = [c_void_p, c_void_p]
x.XLookupKeysym.restype = c_ulong
x.XLookupKeysym.argtypes = [c_void_p, c_int]

WIDTH, HEIGHT = 640, 360


class Event(ctypes.Structure):  # XKeyEvent, and XButtonEvent is the same up to here
    _fields_ = [
        ("type", c_int),
        ("serial", c_ulong),
        ("sent", c_int),
        ("display", c_void_p),
        ("window", c_ulong),
        ("root", c_ulong),
        ("child", c_ulong),
        ("time", c_ulong),
        ("x", c_int),
        ("y", c_int),
        ("rest", c_int * 40),
    ]


def main() -> None:
    display = x.XOpenDisplay(None)
    window = x.XCreateSimpleWindow(display, x.XDefaultRootWindow(display), 0, 0, WIDTH, HEIGHT, 0, 0, 0)
    x.XSelectInput(display, window, 1 | 2 | 4 | 64)  # keys down and up, buttons, movement
    x.XMapWindow(display, window)
    pen = x.XCreateGC(display, window, 0, None)
    still = "still" in sys.argv
    started, mark, held, event = time.monotonic(), None, set(), Event()
    while True:
        while x.XPending(display):
            x.XNextEvent(display, ctypes.byref(event))
            if event.type == 4:
                mark = event.x, event.y
            if event.type not in (2, 3):
                continue
            key = chr(x.XLookupKeysym(ctypes.byref(event), 0) & 0xFF)
            (held.add if event.type == 2 else held.discard)(key)
            print(f"{'down' if event.type == 2 else 'up'} {key} {time.monotonic() - started:.3f}", flush=True)
        if "c" in held:
            os.kill(os.getpid(), signal.SIGSEGV)
        if "q" in held:
            return
        while "h" in held:
            continue
        at = 100 if still else int((time.monotonic() - started) * 100) % WIDTH
        for colour, box in (
            (0xAA0000 if "j" in held else 0x203050, (0, 0, WIDTH, HEIGHT)),
            (0xFFFFFF, (at, 100, 20, 20)),
            (0x00FF00, (mark[0] - 5, mark[1] - 5, 10, 10) if mark else (0, 0, 1, 1)),
        ):
            x.XSetForeground(display, pen, colour)
            x.XFillRectangle(display, window, pen, *box)
        x.XFlush(display)
        time.sleep(1 / 60)


main()
