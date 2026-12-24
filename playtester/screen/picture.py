"""Pictures of the screen: how two of them differ, and how they are packed. Standard library only."""

from __future__ import annotations

import ctypes
import struct
import zlib
from dataclasses import dataclass
from functools import cache, cached_property

JPEG_QUALITY = 85
_TILE = 16  # pixels between two samples
_BGRX, _420, _FAST = 3, 2, 2048  # names in turbojpeg.h: TJPF_BGRX, TJSAMP_420, TJFLAG_FASTDCT


def changed_tiles(one: bytes, other: bytes, line: int, across: int) -> float:
    """Which part of two pictures of the same size is different, from 0 to 1. `line` and `across` are the
    bytes in a line of the picture and in a tile. Tiles are used, so that a small thing that moves is not
    missed."""
    tiles = different = 0
    for start in range(0, len(one), line * _TILE):
        rows = [
            at
            for at in range(start, min(start + line * _TILE, len(one)), line)
            if one[at : at + line] != other[at : at + line]
        ]
        tiles += -(-line // across)
        if rows:
            different += sum(
                any(
                    one[row + left : row + left + across] != other[row + left : row + left + across]
                    for row in rows
                )
                for left in range(0, line, across)
            )
    return different / max(tiles, 1)


@dataclass(frozen=True)
class Picture:
    """Four bytes for each point: blue, green, red, and one that means nothing."""

    width: int
    height: int
    pixels: bytes

    def is_blank(self) -> bool:
        """Whether every point has the same colour, as when a game draws nothing."""
        first = self.pixels[:4]
        line = first * self.width
        if self.pixels[: len(line)] != line:
            return False
        return self.pixels == first * (self.width * self.height)

    def changed(self, other: Picture) -> float:
        """Which part of the picture is different, from 0 to 1."""
        if (self.width, self.height) != (other.width, other.height):
            return 1.0
        if self.pixels == other.pixels:
            return 0.0
        return changed_tiles(self.pixels, other.pixels, self.width * 4, _TILE * 4)

    def png(self) -> bytes:
        rgb = bytearray(self.width * self.height * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = self.pixels[2::4], self.pixels[1::4], self.pixels[0::4]
        line = self.width * 3
        rows = b"".join(b"\0" + rgb[at : at + line] for at in range(0, len(rgb), line))

        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        header = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows, 6))
            + chunk(b"IEND", b"")
        )

    def packed(self, kind: str) -> bytes:
        """A JPEG if that is wanted and this machine can make one, else a PNG."""
        return (self._jpeg() if kind == "jpeg" else None) or self.png()

    def _jpeg(self) -> bytes | None:
        library = _turbojpeg()
        if library is None:
            return None
        room, size = ctypes.c_void_p(), ctypes.c_ulong()
        handle = library.tjInitCompress()
        try:
            failed = library.tjCompress2(
                *(handle, self.pixels, self.width, 0, self.height, _BGRX),
                *(ctypes.byref(room), ctypes.byref(size), _420, JPEG_QUALITY, _FAST),
            )
            return None if failed else ctypes.string_at(room, size.value)
        finally:
            if room:
                library.tjFree(room)
            library.tjDestroy(handle)


@cache
def _turbojpeg() -> ctypes.CDLL | None:
    try:
        library = ctypes.CDLL("libturbojpeg.so.0")
    except OSError:
        return None
    handle, number, pointer = ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p
    library.tjInitCompress.restype = handle
    library.tjCompress2.argtypes = [
        *(handle, ctypes.c_char_p, number, number, number, number),
        *(ctypes.POINTER(pointer), ctypes.POINTER(ctypes.c_ulong), number, number, number),
    ]
    library.tjFree.argtypes = [pointer]
    library.tjDestroy.argtypes = [handle]
    return library


class PngPicture:
    """A picture that the browser has already packed. It is unpacked only as far as a comparison needs."""

    def __init__(self, png: bytes, jpeg: bytes | None = None) -> None:
        self._png, self._jpeg = png, jpeg
        self.width: int
        self.height: int
        self.width, self.height = struct.unpack(">II", png[16:24])

    @cached_property
    def _rows(self) -> bytes:
        """The lines as they are in the file: one byte for the filter, then differences to the neighbours. Two
        pictures that are the same at a place are the same here, and a change does not spread beyond the next
        point."""
        data, at = [], 8
        while at < len(self._png):
            size = int.from_bytes(self._png[at : at + 4], "big")
            if self._png[at + 4 : at + 8] == b"IDAT":
                data.append(self._png[at + 8 : at + 8 + size])
            at += size + 12
        return zlib.decompress(b"".join(data))

    @property
    def _line(self) -> int:
        return len(self._rows) // self.height

    def is_blank(self) -> bool:
        if len(self._png) > 60_000:
            return False
        rows, line, depth = self._rows, self._line, (self._line - 1) // self.width
        if rows[line : 2 * line] * (self.height - 1) != rows[line:]:
            return False
        first = _unfilter(rows[:line], bytes(line - 1), depth)
        return first == first[:depth] * self.width and _unfilter(rows[line : 2 * line], first, depth) == first

    def changed(self, other: PngPicture) -> float:
        if self._png == other._png:
            return 0.0
        if len(self._rows) != len(other._rows):
            return 1.0
        return changed_tiles(self._rows, other._rows, self._line, _TILE * 3)

    def packed(self, kind: str) -> bytes:
        return self._jpeg if kind == "jpeg" and self._jpeg else self._png


def _unfilter(row: bytes, above: bytes, depth: int) -> bytes:
    """One line of a PNG, with the differences undone."""
    kind, out = row[0], bytearray(row[1:])
    for at in range(len(out)):
        left = out[at - depth] if at >= depth else 0
        up, corner = above[at], above[at - depth] if at >= depth else 0
        if kind == 1:
            guess = left
        elif kind == 2:
            guess = up
        elif kind == 3:
            guess = (left + up) // 2
        elif kind == 4:
            ways = left + up - corner
            guess = min((left, up, corner), key=lambda one: abs(ways - one))
        else:
            guess = 0
        out[at] = (out[at] + guess) & 0xFF
    return bytes(out)
