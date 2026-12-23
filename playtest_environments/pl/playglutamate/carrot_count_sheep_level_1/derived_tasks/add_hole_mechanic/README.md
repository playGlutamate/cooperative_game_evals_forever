# Add the hole mechanic

An agent gets the source of level 1, the original art for a hole and a written spec. It has to add holes to the
game without breaking anything, then design a level that can't be won without them.

**Measures:** playable multi-mechanic game development.

| | |
|---|---|
| Tools | `bash` and `view_image` in a container with the game, Pillow and pytest |
| Collected | The whole patched `environment/` folder |
| Pass | Every check below |
| Reward | The share of the 15 new features that work, halved if level 1 or the existing pictures changed |

## Checks

- **Rules:** `hole_blocks_carrot`, `smaller_sheep`, `equal_sheep`, `bigger_sheep`, `lines_of_sheep` and
  `level_codes` are small boards with answers written by hand. `random_boards` compares 400 random boards with the
  reference game, move by move.
- **State:** `undo_and_restart` and `load_state`, including states saved before holes existed.
- **Nothing broken:** `level_1_unchanged` and `pictures_unchanged`. These earn nothing, they only cost.
- **Drawing:** `holes_drawn` compares hole tiles with the reference picture and allows 3% of pixels to differ.
- **Level:** `level_solved`, `level_needs_holes`, `level_is_new` and `level_plays_in_submission`. An exhaustive
  search proves that no win exists without pushing a sheep into a hole.

**Weak spot:** `web_mentions_holes` only looks for the hole art and `holes` in `web/render.js`. The verifier has no
browser, so a broken web version can still pass. Play it yourself before trusting it. Whether the level is fun is
not graded either.

## How it is graded safely

Submitted code runs as a throwaway user in a second root filesystem, with limits on time, memory, output and
processes. The reference game and the verdict don't exist there. It only sees the questions, and its answers are
judged outside. The level is checked with the reference game alone.

The reference is the shipped game plus `task/solution/holes.patch`, applied when the image is built. If you change
the game, the build fails until the patch is updated. Rollouts include a replay of the delivered level. Its states
are stored rather than recomputed, because the shipped game has no holes.

**Spoilers:** `task/solution/` holds a working patch and level.

```bash
uv run python -m core.cli check add_hole_mechanic
uv run python -m core.cli run add_hole_mechanic --model claude-opus-5-6
```

The art, including `task/workspace/art/hole.png`, is CC BY-NC 4.0: see the
[art license](../../environment/assets/LICENSE.md). The code is Apache-2.0.
