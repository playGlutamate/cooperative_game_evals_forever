# port_to_gba

Capability: `playable_multi_mechanic_game_development`. The agent gets the Python game, a set of tiles and a bare ARM
compiler, and must deliver **a Game Boy Advance cartridge that plays the same**.

![The Python puzzle running as a Game Boy Advance cartridge](../../../../../../docs/media/port_to_gba.gif)

*Our reference port, about 200 lines of C with no console library.*

The verifier plays about 50 games in [mGBA](https://mgba.io) beside the Python game, and compares the board on the
screen tile by tile after every press. It writes hidden levels into the cartridge, so a recording of level 1 fails.
`replay.json` and its frames show the submitted cartridge winning level 1, with whatever the agent drew beside the
board.

Twelve ports with one mistake each (no merging, a held button that repeats, undo that remembers blocked moves, water
you can walk on, and so on) were tried on the verifier, and it failed all of them.

## Files

- `task/solution/`: the reference port, `start.s`, `carrot.c` and `build.py`.
- `art/make_tiles.py` shrinks the game's sprites into `task/workspace/tiles.*`. Raise the task version if you change it.
- `tests/` checks the grader without a compiler. `core.cli check port_to_gba` builds and plays the reference.

The tiles are made from the game's art, which is [CC BY-NC 4.0](../../environment/assets/LICENSE.md): no commercial use.
The cartridge has no boot logo, so an original console will not start it.
