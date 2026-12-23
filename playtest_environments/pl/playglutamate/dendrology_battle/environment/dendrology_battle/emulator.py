"""A headless Game Boy Advance: a typed wrapper around `emulator/gba_host.c`, which drives mGBA."""

from __future__ import annotations

import ctypes
import os
import sys
from enum import IntFlag
from functools import cache
from pathlib import Path

ABI = 1
WIDTH, HEIGHT = 240, 160
FRAME_RATE = 16_777_216 / 280_896
SOUND_RATE = 32_768
EMULATOR = Path(__file__).resolve().parent.parent / "emulator"
LIBRARY_VARIABLE = "GBA_HOST_LIBRARY"


class Key(IntFlag):
    NONE = 0
    A = 1 << 0
    B = 1 << 1
    SELECT = 1 << 2
    START = 1 << 3
    RIGHT = 1 << 4
    LEFT = 1 << 5
    UP = 1 << 6
    DOWN = 1 << 7
    R = 1 << 8
    L = 1 << 9


class EmulatorError(RuntimeError):
    """The emulator library is missing or wrong, or it refused what it was given."""


def library_path() -> Path:
    suffix = "dylib" if sys.platform == "darwin" else "so"
    default = EMULATOR / "build" / f"libgba_host.{suffix}"
    return Path(os.environ.get(LIBRARY_VARIABLE) or default)


@cache
def _load(path: Path) -> ctypes.CDLL:
    build = f"Build it with:\n  {EMULATOR / 'build.sh'}"
    if not path.is_file():
        raise EmulatorError(f"The emulator library is not at {path}. {build}")
    try:
        library = ctypes.CDLL(str(path))
        library.gba_abi.restype = ctypes.c_uint32
        found = library.gba_abi()
    except (OSError, AttributeError) as error:
        raise EmulatorError(f"The emulator library at {path} does not load: {error}. {build}") from error
    if found != ABI:
        raise EmulatorError(f"The emulator library at {path} has ABI {found}, this code needs {ABI}. {build}")

    handle, data, size, u32 = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32
    signatures: dict[str, tuple[type | None, list[type]]] = {
        "gba_core_commit": (data, []),
        "gba_open": (handle, [data, size]),
        "gba_close": (None, [handle]),
        "gba_reset": (None, [handle]),
        "gba_set_keys": (None, [handle, u32]),
        "gba_run": (None, [handle, u32, ctypes.c_int]),
        "gba_picture": (None, [handle, data]),
        "gba_sound_ready": (size, [handle]),
        "gba_sound": (None, [handle, data]),
        "gba_read": (None, [handle, u32, data, size]),
        "gba_write": (None, [handle, u32, data, size]),
        "gba_state_size": (size, [handle]),
        "gba_save_state": (None, [handle, data]),
        "gba_load_state": (ctypes.c_int, [handle, data]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(library, name)
        function.restype, function.argtypes = result, arguments
    return library


class Emulator:
    """One console with one cartridge. The same ROM, keys and writes give the same frames everywhere."""

    def __init__(self, rom: bytes) -> None:
        self._library = _load(library_path())
        self._handle = self._library.gba_open(rom, len(rom))
        if not self._handle:
            raise EmulatorError("this is not a Game Boy Advance ROM")

    def __del__(self) -> None:
        if handle := getattr(self, "_handle", None):
            self._library.gba_close(handle)

    @property
    def core_commit(self) -> str:
        return str(self._library.gba_core_commit().decode())

    def reset(self) -> None:
        """Switch off and on. All memory is cleared, and no frame has run yet."""
        self._library.gba_reset(self._handle)

    def set_keys(self, keys: Key) -> None:
        """Hold exactly these buttons until the next call."""
        self._library.gba_set_keys(self._handle, int(keys))

    def run(self, frames: int = 1, *, draw: bool = True) -> None:
        """Without `draw` it is faster and `picture` is stale; the machine does the same either way."""
        if frames < 0:
            raise ValueError("cannot run backwards")
        self._library.gba_run(self._handle, frames, int(draw))

    def picture(self) -> bytes:
        """The last drawn frame: 240x160 pixels, 3 bytes each (red, green, blue), from the top left."""
        out = ctypes.create_string_buffer(WIDTH * HEIGHT * 3)
        self._library.gba_picture(self._handle, out)
        return out.raw

    def sound(self) -> bytes:
        """What the last `run` played: 16-bit little-endian stereo at SOUND_RATE."""
        out = ctypes.create_string_buffer(self._library.gba_sound_ready(self._handle) * 4)
        self._library.gba_sound(self._handle, out)
        return out.raw

    def read(self, address: int, size: int) -> bytes:
        out = ctypes.create_string_buffer(size)
        self._library.gba_read(self._handle, address, out, size)
        return out.raw

    def write(self, address: int, data: bytes) -> None:
        self._library.gba_write(self._handle, address, data, len(data))

    def save_state(self) -> bytes:
        """The whole machine except the held keys, only for `load_state` with the same ROM."""
        out = ctypes.create_string_buffer(self._library.gba_state_size(self._handle))
        self._library.gba_save_state(self._handle, out)
        return out.raw

    def load_state(self, state: bytes) -> None:
        if len(state) != self._library.gba_state_size(self._handle):
            raise EmulatorError("this is not a saved machine state")
        if not self._library.gba_load_state(self._handle, state):
            raise EmulatorError("the emulator refused the saved machine state")
