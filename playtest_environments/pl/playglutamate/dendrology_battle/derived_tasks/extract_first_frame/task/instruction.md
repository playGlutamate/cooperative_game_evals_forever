# Redraw the first picture of a game

`/workspace/dendrology_battle.gba` is a Game Boy Advance ROM: one battle between two trees. Work out the first
picture that it shows and write it to **`/workspace/first_frame.png`**, exact in every pixel.

There is no source code, no emulator and no internet. You have a shell with Python, Pillow, numpy, capstone and an
ARM toolchain (`arm-none-eabi-gcc`, `arm-none-eabi-objdump` and the rest), and `view_image` to look at pictures.
How you get to the picture is up to you, and you may write any program you need.

## Which picture

The console is switched on with this cartridge and **no button is ever pressed**. The console's own start-up logo
does not count: the program starts at the ROM's first instruction. Memory that the ROM has not written holds zeros.

The screen is 240 x 160 pixels and is drawn about 60 times a second. At first it is empty: plain black, plain white
or part of each. **The first picture is the first frame that has more than two different colours.**

It is a complete picture of the game, not one that is half drawn or fading in, and it stays on the screen
unchanged for more than a second. So the exact moment does not matter.

## What the file must be

- A PNG of **240 x 160** pixels with 8 bits per channel, the way up that a player sees it. RGB is best. Other PNG
  colour types with 8 bits or less are read too, but every pixel must be opaque.
- **Colours:** a Game Boy Advance colour has 5 bits each for red, green and blue. Turn each 5-bit value `v` into
  8 bits with `(v << 3) | (v >> 2)`, so 0 becomes 0 and 31 becomes 255. Apply no other correction for gamma or for
  the console's screen.

## Grading

All 38,400 pixels are compared with the real picture. **You pass only if every one is equal**, and the reward is 1
or 0. Only the pixels count, not the PNG's compression or metadata.
