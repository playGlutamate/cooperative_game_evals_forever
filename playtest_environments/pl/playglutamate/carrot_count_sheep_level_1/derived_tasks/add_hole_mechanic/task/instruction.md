Add a new mechanic, holes, to a small puzzle game, then design a level that needs it.

`/workspace/environment` holds the game: a carrot pushes numbered sheep into a pen in the order 3, 2, 1, then
walks in. Its `README.md` explains the current rules, and `python -m carrot_count_sheep --moves URDL` plays moves
without a browser. `/workspace/art/hole.png` is the art for the hole. `/workspace/interfaces` is a library the game
imports; leave it alone. `PYTHONPATH` is already set, Pillow and pytest are installed, and there is no network.

Only `/workspace/environment` is collected. Change it in place and keep existing names and signatures: we use the
game through `CarrotCountSheepEnv(level_path)` in `carrot_count_sheep/env.py`.

## 1. The rules

A hole sits on a floor tile and has a value from 1 to 9.

- A carrot can't walk into a hole. The move changes nothing.
- When a sheep of value `v` is pushed into a hole of value `h`:
  - `v < h`: the sheep is gone and the hole's value becomes `h - v`.
  - `v == h`: the sheep and the hole are both gone. The tile is now ordinary floor.
  - `v > h`: the hole is gone and a sheep of value `v - h` stands on that tile.
- When a line of sheep is pushed and the tile in front of it is a hole, only the front sheep goes in. The sheep
  behind it, and the carrot, each move up one tile as in any other push. Nothing merges.
- Everything else stays the same, including merging against walls, water and other carrots, the pen, losing, and
  levels with more than one carrot.

## 2. Level files and state

- The level code for a hole is `h1` to `h9`, for example `h3`. Any other code starting with `h`, such as `h0`, is a
  `ValueError`, like other unknown codes.
- `state()` and `view()` gain one key, `holes`: a list of `[x, y, value]` sorted the same way as `sheep`. It is
  always there, and is `[]` when there are no holes. The boards inside `undo` have it too. Add no other keys.
- `undo` and `restart` bring holes back. `load_state(state())` resumes exactly, holes included.
- `load_state` still accepts older states that have no `holes` key, on the board or inside `undo`. They have no
  holes.
- Level 1 (`levels/level_01.txt`, the default level) plays exactly as before.

## 3. Drawing

In `carrot_count_sheep/render.py`:

- Copy the art to `environment/assets/hole.png`. It holds two 128x128 frames, one above the other. Draw the top
  one, scaled to the tile the same way as the other sprites, over the grass.
- Draw the hole's value on top, with the same digit art, size and position as a sheep with that value, but with
  every visible digit pixel in solid white, because black digits can't be seen on a black hole.
- Everything outside a hole's tile, and every picture without holes, stays identical pixel for pixel.

Do the same in `web/render.js`: load `hole.png` in `loadSprites` and draw `state.holes` in `drawState`. We have no
browser to test this with, so our check only looks for the name of the hole art and for `holes` in the code,
outside comments. Please still make it work: people will play your version.

## 4. A level that needs holes

Write a level to `environment/levels/hole_level.txt` and a winning solution to
`environment/levels/hole_level_solution.txt`. The solution is a string of the letters `U`, `D`, `L` and `R`, at most
500 of them. Spaces and line breaks are ignored.

- At most 12 tiles wide and 10 tiles tall, with exactly one carrot and at least one hole.
- The same goal as level 1: pen 3, 2, 1, then walk in. Leave the countdown at its default of 3.
- Playing the solution from the start wins the level, both in our implementation and in yours.
- **The level can't be won without pushing a sheep into a hole.** We check this by trying everything else: starting
  from the first position, we search every position that can be reached without a push into a hole and without
  losing. A position is the place of the carrot, the place and value of every sheep, and the sheep already penned.
  The check fails if the search finds a win, or if it is not finished after 300,000 positions. Small rooms and few
  sheep keep it small.
- It isn't level 1 with holes added: with its holes turned into floor, the level must differ from level 1, and
  from level 1 rotated or mirrored.

## How it is graded

We run your game against ours on hand-made cases and on many random boards with one to three carrots, and compare
every state and `changed` flag. You pass if every requirement above holds. Partial credit is the share of the new
features that work, halved if level 1 or the existing pictures changed.

Your code runs in a sandbox with Python and Pillow only. There it can't write files, start processes or threads,
or use the network, and it gets a few seconds per group of checks and 512 MB of memory. `environment/` must stay
under 20 MB and 2,000 files, and symbolic links are ignored.
