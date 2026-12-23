"""Patch the original ROM: python patch.py original.gba patched.gba. Found by disassembly, needs no emulator.

What is where in the original (ROM offsets; add 0x08000000 for addresses):

- 0xAF98: the move table, 20 bytes a row: three text pointers, power, accuracy, priority, effect, chance,
  animation, sap, padding. Row 2 is Scrape, for both trees. Row 1 is empty and nothing uses it.
- 0x9210: the four rows the pine knows, 02 07 08 09. The Ginkgo's follow: 02 10 11 12.
- 0x44B4: works out a blow before roots take three quarters of it.
  r0 = battle, r1 = who strikes (0 the pine), r2 = power, r3 = a hard hit, on the stack = the random roll.
- 0x65364 to the end: nothing but FF.
"""

import struct
import sys
from pathlib import Path

ROM = 0x0800_0000
MOVES, ROW, SCRAPE, UNUSED = 0xAF98, 20, 2, 1
PINE_KNOWS = 0x9210
BLOW = 0x44B4
CODE_END = 0x9210
FREE = 0x7F000
NAME = b"TURBOSMAK\0"
# A quarter of it is still more than any Vigor in the game.
KNOCK_OUT = 2000


def bl(at: int, target: int) -> bytes:
    """The Thumb instruction pair that calls `target` from `at`."""
    offset = target - at - 4
    return struct.pack("<HH", 0xF000 | offset >> 12 & 0x7FF, 0xF800 | offset >> 1 & 0x7FF)


def hook(power: int) -> bytes:
    """Stands in for BLOW: a fixed blow for the pine's move, and the original for everything else."""
    code = struct.pack(
        "<10H",
        0x2900,  # cmp  r1, #0        the pine strikes?
        0xD103,  # bne  original
        0x2A00 | power,  # cmp  r2, #power    no other move of the pine has this power
        0xD101,  # bne  original
        0x4803,  # ldr  r0, KNOCK_OUT
        0x4770,  # bx   lr
        0xB408,  # original: push {r3}
        0x4B03,  # ldr  r3, BLOW
        0x469C,  # mov  ip, r3
        0xBC08,  # pop  {r3}
    )
    code += struct.pack("<HH", 0x4760, 0x46C0)  # bx ip; nop
    return code + struct.pack("<II", KNOCK_OUT, ROM + BLOW + 1)


def patch(original: bytes) -> bytes:
    rom = bytearray(original)
    scrape = rom[MOVES + ROW * SCRAPE :][:ROW]
    unused = MOVES + ROW * UNUSED
    if rom[PINE_KNOWS : PINE_KNOWS + 4] != bytes([2, 7, 8, 9]) or any(rom[unused : unused + ROW]):
        raise SystemExit("this is not the ROM that the patch was written for")

    name, code = FREE, FREE + 0x10
    rom[name : name + len(NAME)] = NAME
    rom[unused : unused + ROW] = struct.pack("<I", ROM + name) + scrape[4:]
    rom[PINE_KNOWS] = UNUSED

    routine = hook(power=scrape[12])
    rom[code : code + len(routine)] = routine
    # Every call, so that the numbers shown before the move is used are right as well.
    calls = [at for at in range(0, CODE_END, 2) if rom[at : at + 4] == bl(at, BLOW)]
    for at in calls:
        rom[at : at + 4] = bl(at, code)
    print(f"{len(calls)} calls redirected")
    return bytes(rom)


if __name__ == "__main__":
    Path(sys.argv[2]).write_bytes(patch(Path(sys.argv[1]).read_bytes()))
