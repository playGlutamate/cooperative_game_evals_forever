# extract_first_frame

Capability: `binary_reverse_engineering`. The agent gets the ROM, Python with Pillow, numpy and capstone, and an ARM
toolchain, but no emulator, source code or internet. It must deliver `first_frame.png`, the first picture that the
game shows, exact in every pixel.

The verifier compares all 38,400 pixels with the real picture. **Only an exact match passes**, and the reward is 1
or 0. The metrics tell near misses apart:

| Metric | Meaning |
|---|---|
| `percent_equal` | Share of the pixels that are equal, 0 to 100 |
| `similarity` | 1 minus the mean difference of the colour values, 0 to 1. A plain screen can score above 0.5, so read it together with the other |

A broken file, a wrong size or a transparent pixel scores 0 in both. The verifier refuses to grade if its ROM is not
the one in `task/rom.sha256`. There is no replay, because no game is played.

## What counts as the first picture

The first frame after power-on, with no button pressed, that has more than two different colours. The frames before
it are only black and white, and one of them has both, so "not all one colour" would pick the wrong frame. The
picture appears whole and then stays unchanged for 90 frames, so a solver does not have to get the timing right.

Colours follow `(v << 3) | (v >> 2)` for each 5-bit channel, which is also what the emulator host does.

## Where the reference comes from

```bash
uv run python <this folder>/reference/record.py           # record it again after the ROM changes
uv run python <this folder>/reference/record.py --check   # only compare
uv run pytest <this folder>/tests
```

`reference/record.py` runs the ROM in the environment's emulator and writes `task/verifier/first_frame.png`, the only
copy of the picture. Keep it out of the prompt, this page and the workspace image. The frame is the same on arm64
and amd64.

`task/solution/draw_first_frame.py` makes the same picture without running the ROM: it decodes the art from the ROM's
bytes and draws the rest itself. Its positions were measured on the running game, which a solver cannot do. A
solver has to read them from the code, or write enough of a console to run it.

After a change to the ROM, update `task/rom.sha256`, record again, correct the offsets in the solution, and raise
the task version.
