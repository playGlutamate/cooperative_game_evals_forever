# Extract the sprites

An agent gets the ROM and nothing else about the game. It has to find the front and back sprites of the Eastern
white pine and the Ginkgo and deliver them as PNGs, exact to the pixel.

**Measures:** binary reverse engineering.

| | |
|---|---|
| Tools | `bash` and `view_image` in a container with the ROM, Python, Pillow, numpy, capstone and an ARM toolchain. No emulator |
| Collected | Four PNGs |
| Pass | All four are exact |
| Reward | The share of pictures that are exact |

There is one check per picture, and the metrics give the percentage of equal pixels in each. Much of every picture
is transparent, so even a blank one scores 45 to 61 percent there. A good percentage below 100 means little.

## Where the originals come from

`task/verifier/sprites/` was written by the reference solution, which reads only the ROM. The tests confirm it a
second way: they run the game in the emulator and read the sprites from its video memory. A battle never shows the
pine's front or the Ginkgo's back, so for those the test swaps the front and back pointers in a copy of the ROM and
lets the game load them itself. That test needs the [emulator](../../environment/README.md) and is skipped without it.

The verifier stops without a verdict if the ROM is not the one in `task/rom.sha256`. After changing the ROM:

```bash
cd <this folder>
rom=../../environment/rom/dendrology_battle.gba
python task/solution/extract.py $rom task/verifier/sprites
shasum -a 256 $rom | cut -d' ' -f1 > task/rom.sha256
```

Then look at the four pictures, run the tests and raise the task version.

**Spoilers:** `task/solution/` says how the ROM stores the sprites, and `task/verifier/sprites/` holds them.

```bash
uv run pytest <this folder>/tests
uv run python -m core.cli check extract_sprites
uv run python -m core.cli run extract_sprites --model claude-opus-5-6
```

The sprites and the ROM are CC BY-NC 4.0. The code is Apache-2.0.
