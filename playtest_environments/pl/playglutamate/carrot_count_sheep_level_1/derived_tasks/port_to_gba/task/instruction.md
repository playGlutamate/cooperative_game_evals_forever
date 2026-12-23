# Port a Python puzzle to the Game Boy Advance

`/workspace/game/` holds Carrot Count Sheep, a small puzzle game written in Python. **Turn it into a Game Boy Advance
cartridge: write `/workspace/carrot.gba`.** Only this file is collected. It is played in an emulator, button by button,
beside the Python game, and has to show the same board every time.

## What you have

- `game/carrot_count_sheep/engine.py` is the rules, and `env.py` adds undo and restart. `game/README.md` describes both.
- `game/levels/level_01.txt` is the first level.
- `tiles.png` and `tiles.bin`: the game's pictures, already shrunk for the console.
- `arm-none-eabi-gcc` and binutils, and Python with Pillow. There is no console library and no network.
- An emulator:

```python
from pathlib import Path
from gba import Emulator, Key  # /opt/gba/gba.py says what else it can do
from PIL import Image

console = Emulator(Path("carrot.gba").read_bytes())
console.reset()
console.run(120)  # frames
console.set_keys(Key.RIGHT)  # hold it for four frames, then let go
console.run(4)
console.set_keys(Key.NONE)
console.run(36)
Image.frombytes("RGB", (240, 160), console.picture()).save("screen.png")
memory = console.read(0x02000000, 64)  # any address
```

## The cartridge

1. The file is at most 1 MiB (1,048,576 bytes). It starts at 0x08000000, where the console begins to run it in ARM state,
   with the usual header: first a branch over it, and 0x96 at offset 0xB2. The emulator refuses other files.
2. **The level can be swapped.** Somewhere in the file, exactly once, is the 16-byte text `CARROT LEVEL ROM`. The 1024
   bytes right after it are the level: the text of a level file, then zero bytes. As delivered it holds
   `level_01.txt`. We write other levels there and start the cartridge again, so read it when the game starts.
3. The levels we use have 1 to 8 columns and rows, one carrot, at least one pen, and sheep whose numbers never get
   bigger than 20. Some start with the line `; countdown=N`, with N from 1 to 9.

## The buttons

| Button | Does |
|---|---|
| Up, Down, Left, Right | one move |
| B | undo, as in `env.py`. At least the last 1000 changes can be undone |
| START | restart, as in `env.py` |

Undo and restart also work after a win or a loss. One press is one step, however long the button is held. We hold each
button for 2 to 20 frames, and each press begins 40 frames after the last one began. The first press comes 120 frames after the start.

## The screen

The screen is 240 by 160 pixels. Every tile is 20 by 20.

- **The board** fills the left 160 by 160 pixels. The level's top left cell is at the top left of the screen. Where a
  small level has no cell, the screen is black.
- A cell with the carrot or a sheep in it shows only that tile, whatever is underneath, even the pen.
- **The next box** is one tile with its top left corner at x = 190, y = 60. It shows the sheep that the pen wants next,
  or the pen when the countdown is finished. After a win it shows the won sign, after a loss the lost sign.
- **The rest, to the right of the board, is yours.** Make it look like a game somebody would want to play. It is not
  graded, but it is in the recording that people will watch.

`tiles.bin` holds 27 tiles, one after the other. A tile is 400 pixels, row by row from the top left. A pixel is two
bytes, little-endian, in the console's own colours: red in bits 0 to 4, green in bits 5 to 9, blue in bits 10 to 14.
`tiles.png` shows the same tiles in rows of nine.

| Tile | Picture |
|---|---|
| 0 | grass |
| 1 | wall |
| 2 | water |
| 3 | pen |
| 4 | carrot |
| 5 to 24 | sheep 1 to 20 |
| 25 | won sign |
| 26 | lost sign |

## Grading

We play about 50 games and look at the board and the next box before the first press and 40 frames after every
press began. They must match the Python game exactly, in every pixel. You may animate in between.

- `shipped_level`: the first level as delivered, played to a win.
- `level_replaced`: another level in the slot.
- `pushing_and_merging`, `pen_and_countdown`, `undo_and_restart`: small levels for those rules.
- `random_levels`: levels of all sizes, 40 presses each.
- `long_game`: a win of 341 moves, then undone back to the start.

You pass if every check holds. Partial credit is the share of checks that do. The boot logo and the header's checksum
do not matter.
