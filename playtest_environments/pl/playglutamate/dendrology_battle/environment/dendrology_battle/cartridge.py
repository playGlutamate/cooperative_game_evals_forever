"""The battle ROM's side of the deal: where it keeps its state, and how a host sets it up and answers it.

Addresses stay in this file. Nothing it returns to an agent may contain one.
"""

from __future__ import annotations

from pathlib import Path

from dendrology_battle.emulator import Emulator, EmulatorError

ROM = Path(__file__).resolve().parent.parent / "rom" / "dendrology_battle.gba"
STATE_ADDRESS = 0x0200_0000
HOST_ADDRESS = 0x0200_0140
CHOICE_ADDRESS = HOST_ADDRESS + 9
MAGIC = b"DNBT"
HOST_MAGIC = b"HOST"
INTERFACE_VERSION = 1
BLOCK_SIZE = 0x107
BOOT_FRAMES = 120
CHOICES = range(1, 6)
"""What the ginkgo can answer in versus: a move slot, 1 to 4, or 5 for ROOT."""


class Cartridge:
    """The battle ROM in an emulator, switched on with a seed and a mode. It knows no rules."""

    def __init__(self, rom: bytes) -> None:
        self.emulator = Emulator(rom)

    def switch_on(self, seed: int = 0, *, versus: bool = False) -> None:
        """Seed 0 is the ROM's own. No frame has run yet when this returns."""
        if not 0 <= seed < 1 << 32:
            raise ValueError("the seed must be a 32-bit number, 0 or more")
        self.emulator.reset()
        self.emulator.write(HOST_ADDRESS, HOST_MAGIC + seed.to_bytes(4, "little") + bytes([versus, 0]))

    def wait_for_boot(self, *, draw: bool = True) -> None:
        for _ in range(BOOT_FRAMES):
            self.emulator.run(draw=draw)
            block = self.block()
            if block[:4] == MAGIC:
                if block[4] != INTERFACE_VERSION:
                    raise EmulatorError(f"the ROM speaks interface {block[4]}, this host {INTERFACE_VERSION}")
                return
        raise EmulatorError("this ROM is not the battle: it never showed its state")

    def block(self) -> bytes:
        """The state block, for the functions in `view.py`."""
        return self.emulator.read(STATE_ADDRESS, BLOCK_SIZE)

    def answer(self, choice: int) -> None:
        """The ginkgo's choice in versus. The ROM takes it soon, or refuses an illegal one."""
        if choice not in CHOICES:
            raise ValueError(f"the ginkgo chooses {CHOICES[0]} to {CHOICES[-1]}, not {choice!r}")
        self.emulator.write(CHOICE_ADDRESS, bytes([choice]))

    def answer_pending(self) -> bool:
        return self.emulator.read(CHOICE_ADDRESS, 1) != b"\0"
