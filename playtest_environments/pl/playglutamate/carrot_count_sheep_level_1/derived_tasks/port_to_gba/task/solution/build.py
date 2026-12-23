"""Build the reference port in /workspace. Needs what the workspace has: Pillow and arm-none-eabi-gcc."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SOURCE = Path(__file__).resolve().parent
WORKSPACE = Path(sys.argv[1] if len(sys.argv) > 1 else "/workspace")
SLOT = 1024
DARK, LIGHT, SOFT = (24, 40, 32), (248, 248, 232), (144, 176, 144)


def panel() -> bytes:
    """The strip to the right of the board: 80 by 160."""
    image = Image.new("RGB", (80, 160), DARK)
    draw = ImageDraw.Draw(image)
    lines = [
        (6, 12, "Carrot", LIGHT),
        (20, 12, "Count Sheep", LIGHT),
        (42, 10, "next", SOFT),
        (108, 10, "B  undo", SOFT),
        (124, 10, "START", SOFT),
        (136, 10, "restart", SOFT),
    ]
    for y, size, text, colour in lines:
        draw.text((40, y), text, colour, ImageFont.load_default(size), anchor="mt")
    draw.rectangle((27, 57, 52, 82), outline=LIGHT)
    data = image.tobytes()
    return b"".join(
        (r >> 3 | g >> 3 << 5 | b >> 3 << 10).to_bytes(2, "little")
        for r, g, b in zip(data[::3], data[1::3], data[2::3], strict=True)
    )


def main() -> None:
    build = WORKSPACE / "build"
    build.mkdir(exist_ok=True)
    (build / "panel.bin").write_bytes(panel())
    (build / "tiles.bin").write_bytes((WORKSPACE / "tiles.bin").read_bytes())
    level = (WORKSPACE / "game" / "levels" / "level_01.txt").read_bytes()
    (build / "level.bin").write_bytes(level.ljust(SLOT, b"\0"))
    flags = "-mcpu=arm7tdmi -mthumb -mthumb-interwork -O2 -std=c11 -Wall -Wextra -ffreestanding"
    flags += " -fno-builtin -fno-tree-loop-distribute-patterns -nostdlib"
    files = [str(SOURCE / name) for name in ("start.s", "carrot.c")]
    link = ["-T", str(SOURCE / "rom.ld"), "-Wl,--no-warn-rwx-segments", "-o", "carrot.elf", *files, "-lgcc"]
    subprocess.run(["arm-none-eabi-gcc", *flags.split(), *link], cwd=build, check=True)
    subprocess.run(
        ["arm-none-eabi-objcopy", "-O", "binary", "carrot.elf", "carrot.gba"], cwd=build, check=True
    )
    rom = bytearray((build / "carrot.gba").read_bytes())
    rom[0xBD] = -(sum(rom[0xA0:0xBD]) + 0x19) & 0xFF
    (WORKSPACE / "carrot.gba").write_bytes(rom)


if __name__ == "__main__":
    main()
