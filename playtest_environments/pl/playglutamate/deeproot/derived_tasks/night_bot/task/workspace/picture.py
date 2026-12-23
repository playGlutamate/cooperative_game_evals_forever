"""Draws a world as a PNG with Python alone: from above on the left, cut open from the side on the right."""

import struct
import zlib

from deeproot.blocks import LAYER, PALETTE, ROW, SX, SY, SZ

CELL, WIDE, HIGH, GAP = 14, 21, 15, 10
SKY, DARK, FRAME = (176, 210, 236), (52, 60, 92), (24, 22, 30)
YOU, HUSK, ANIMAL = (40, 120, 255), (230, 30, 40), (255, 246, 226)
COLOURS = {
    "stone": (128, 130, 138), "coal_ore": (62, 62, 70),
    "iron_ore": (206, 158, 126), "dirt": (124, 88, 60),
    "grass": (104, 168, 78), "sand": (222, 204, 148),
    "snow": (238, 244, 250), "water": (62, 124, 196),
    "log": (104, 74, 48), "pale_log": (214, 204, 184),
    "leaves": (62, 128, 66), "amber_leaves": (226, 156, 58),
    "plank": (186, 144, 92), "workbench": (255, 236, 0),
    "furnace": (92, 92, 100), "torch": (255, 226, 96),
    "root": (150, 60, 110), "sapling": (148, 255, 120),
    "berry_bush": (196, 60, 84), "bare_bush": (84, 128, 72),
}  # fmt: skip


def _colour(block, air):
    name = PALETTE[block]
    return (
        air
        if name in ("air", "tall_grass", "flower_red", "flower_blue")
        else COLOURS.get(name, (92, 76, 104))
    )


def _panel(game, side):
    """A list of rows of colours, with the bot in the middle."""
    p, air, rows = game.players[0], DARK if game.is_night else SKY, []
    for down in range(HIGH):
        row = []
        for across in range(WIDE):
            x = p.x + across - WIDE // 2
            y, z = (p.y + HIGH // 2 - down, p.z) if side else (0, p.z + down - HIGH // 2)
            if not (0 <= x < SX and 0 <= y < SY and 0 <= z < SZ):
                row.append(FRAME)
            elif side:
                row.append(_colour(game.blocks[x + ROW * z + LAYER * y], air))
            else:
                column = game.blocks[x + ROW * z :: LAYER]
                row.append(next((c for b in reversed(column) if (c := _colour(b, None))), air))
        rows.append(row)

    def mark(x, y, z, colour):
        across, down = x - p.x + WIDE // 2, (HIGH // 2 - (y - p.y)) if side else (z - p.z + HIGH // 2)
        if 0 <= across < WIDE and 0 <= down < HIGH and (not side or abs(z - p.z) <= 1):
            rows[down][across] = colour

    for m in game.mobs:
        for up in range(2 if m.kind == "husk" else 1):
            mark(m.x, m.y + up, m.z, HUSK if m.kind == "husk" else ANIMAL)
    for up in range(2):
        mark(p.x, p.y + up, p.z, YOU)
    return rows


def png(games):
    """One row of the picture for each moment."""
    width = 2 * WIDE * CELL + 3 * GAP
    lines = [bytes(FRAME) * width] * GAP
    for game in games:
        above, side = _panel(game, side=False), _panel(game, side=True)
        for left, right in zip(above, side, strict=True):
            edge = bytes(FRAME)
            half = [b"".join((bytes(c) * (CELL - 1) + edge) for c in row) for row in (left, right)]
            line = edge * GAP + half[0] + edge * GAP + half[1] + edge * GAP
            lines += [line] * (CELL - 1) + [edge * width]
        lines += [bytes(FRAME) * width] * GAP
    data = zlib.compress(b"".join(b"\0" + line for line in lines))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    head = struct.pack(">IIBBBBB", width, len(lines), 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", data) + chunk(b"IEND", b"")
