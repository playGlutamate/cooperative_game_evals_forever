# Extract the battle sprites

`/workspace/dendrology_battle.gba` is a Game Boy Advance ROM: one battle between two trees that are drawn as
animals, an Eastern white pine and a Ginkgo. Get four of its sprites out, pixel perfect:

| File | Picture |
|---|---|
| `/workspace/sprites/white_pine_front.png` | the Eastern white pine from the front |
| `/workspace/sprites/white_pine_back.png` | the Eastern white pine from behind |
| `/workspace/sprites/ginkgo_front.png` | the Ginkgo from the front |
| `/workspace/sprites/ginkgo_back.png` | the Ginkgo from behind |

All four are in the ROM, though a battle never shows two of them. There is no source code, no emulator and no
internet. You have a shell with Python, Pillow, numpy, capstone and an ARM toolchain (`arm-none-eabi-gcc`,
`arm-none-eabi-objdump` and the rest), and `view_image` to look at your pictures.

## Which is which

- **Eastern white pine:** a pale, hedgehog-like animal. Its spines are blue-green and white pine needles, and its
  tail is a brown pine cone.
- **Ginkgo:** a green, horned, dragon-like animal. Its wings are yellow, fan-shaped ginkgo leaves.
- **Front:** the animal comes towards you. You see both eyes, the head is on the left of the picture, and it
  stands on its feet.
- **Back:** you look at it from behind. You see one eye, the head is on the right of the picture, and the body is
  cut off below in a straight horizontal line.

This is also the right way round: do not mirror or turn the pictures.

## What each file must be

- A PNG with 8-bit RGBA pixels, **64 x 64**. That is the whole sprite with its empty border: do not crop, move or
  scale it.
- The artwork as it is stored in the ROM, in the colours that the ROM stores for that animal. The game draws
  effects over the sprites, and moves and flashes them. None of that belongs in the pictures.
- **Transparent pixels:** those with colour number 0 of the sprite's palette. Their alpha must be 0. Their red,
  green and blue can be anything.
- **All other pixels:** alpha 255, even where the colour is black or white. A Game Boy Advance colour has 5 bits
  each for red, green and blue. Turn each 5-bit value `v` into 8 bits with `(v << 3) | (v >> 2)`, so 0 becomes 0
  and 31 becomes 255. Apply no other colour or gamma correction.

## Grading

Every pixel of every file is compared with the original. **You pass only if all four pictures are exact.** The
reward is the share of pictures that are exact. Only the stored pixel values count, not the PNG's compression or
metadata. A missing or unreadable file counts as wrong. Only these four files are collected.
