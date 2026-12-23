"""Run one ROM and press its buttons: `press.py <rom>`, names as a JSON list on stdin, pictures on stdout.

It runs without rights in its own process, since it loads what the agent made.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gba import Emulator, Key

BOOT, PER_PRESS = 120, 40
HOLDS = (4, 2, 12, 3, 20, 6)
KEYS = {
    "up": Key.UP,
    "down": Key.DOWN,
    "left": Key.LEFT,
    "right": Key.RIGHT,
    "undo": Key.B,
    "restart": Key.START,
}


def main() -> None:
    console = Emulator(Path(sys.argv[1]).read_bytes())
    console.reset()
    console.run(BOOT - 1, draw=False)
    for number, name in enumerate([None, *json.load(sys.stdin)]):
        if name is not None:
            hold = HOLDS[number % len(HOLDS)]
            console.set_keys(KEYS[name])
            console.run(hold, draw=False)
            console.set_keys(Key.NONE)
            console.run(PER_PRESS - hold - 1, draw=False)
        console.run(1)
        sys.stdout.buffer.write(console.picture())


if __name__ == "__main__":
    main()
