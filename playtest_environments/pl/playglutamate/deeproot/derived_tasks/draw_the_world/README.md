# draw_the_world

Capability: `procedural_3d_scenes`. The agent gets the exact rule for the colour of every pixel, in words and
formulas, and writes a program that draws any block world from any camera. The rule has seven steps: what a ray meets,
the sky, light (sun, open sky, lamps), the sides of a block, haze, water and rounding.

It is about carrying out a precise specification in full. The two example worlds with ten pictures let the agent check
itself, but not grade itself: the hidden worlds are others, and one has another size.

| | |
|---|---|
| Tools | `bash` and `view_image`, in a container with Python, NumPy and Pillow |
| Collected | The folder `painter/` |
| Pass | At least 98% of the pixels are right in 18 of 20 hidden pictures |
| Reward | The share of right pixels, averaged over the pictures, so each part of the rule earns something |

## Is the rule enough?

`tests/second_painter.py` was written from `instruction.md` alone, without NumPy and without the first one's method:
it follows one ray at a time and spreads the light with a queue. It agrees with the reference solution on **every
pixel of all 20 hidden pictures at full size**. The tests repeat this for all 30 pictures at a smaller size, and check
light, shadow, lamps and water by hand on tiny worlds. Both painters have the same author, so a sentence that others
would read in another way may remain.

The reference takes up to 0.4 seconds for a picture on our machine, and the second painter, in plain Python, up to 5.
The limit is 10, so a simple program is fast enough. In the real grader, the second painter passes too.

No model has tried the task yet.

## Shortcuts

| Painter | Reward | Pictures at 98% |
|---|---|---|
| One plain colour, as in the empty painter | 0.00 | 0 of 20 |
| The best plain colour for each picture | 0.15 | 0 of 20 |
| The example picture that fits best | 0.09 | 0 of 20 |
| The sky only | 0.24 | 0 of 20 |
| The sky and a flat meadow | 0.25 | 0 of 20 |
| Everything but the shadows | 0.83 | 1 of 20 |
| Everything but the lamp light | 0.86 | 16 of 20 |
| Everything but the open sky's light | 0.77 | 0 of 20 |
| Everything but the haze | 0.73 | 2 of 20 |
| Everything but the water | 0.94 | 13 of 20 |

Leaving out any single part of the rule is enough to fail. The table is made by `make/shortcuts.py`.

## Submitted code

It runs only in the verifier's `/jail`, as in [`build_the_bot`](../build_the_bot): a throwaway user in a second root
filesystem without the rule in code, the hidden files or the verdict, with no network, no new processes and no
writing. We tried painters that crash, sleep, fork, look around, write files, open the network, fill the memory and
write into the answers. None scored a pixel, and a picture that takes too long costs only itself.

**Weak spot:** the hidden worlds and cameras are in this public repository. An agent with access to the network could
prepare for them; the workspace has none.

## Making the files

```bash
uv run python <this folder>/make/world_files.py    # worlds, cameras and example pictures; raise the version afterwards
```

After a change to the reference painter, copy it to `task/verifier/truth.py`. A test compares them.
