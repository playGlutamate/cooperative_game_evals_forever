# Dendrology Battle

One battle on a Game Boy Advance: your Eastern white pine against a Ginkgo. The game is a real ROM, run by a small
host built on [mGBA](https://mgba.io).

## Play

From the repository root, once:

```bash
playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/setup.sh
```

It needs git, CMake and a C and C++ compiler, and downloads mGBA's source. It says how to get what is missing. Then:

```bash
uv run python playtest_environments/pl/playglutamate/dendrology_battle/environment/play.py
```

Open <http://127.0.0.1:8000>. The program ends when the battle does. With `--versus`, a second person plays the
Ginkgo at the second address it prints. `--port` picks another port and `--seed` another battle.

| Button | Keyboard | API name | Letter |
|---|---|---|---|
| Arrows | Arrow keys or WASD | `up` `down` `left` `right` | `U` `D` `L` `R` |
| A | X or Enter | `a` | `A` |
| B | Z or Backspace | `b` | `B` |
| Select | Shift | `select` | `S` |

The page has the same buttons to click.

## Headless

```bash
uv run python <environment>/play.py --moves AALA          # press A, A, left, A and print the result
uv run python <environment>/play.py --versus --moves AA5  # digits are the Ginkgo's choices
echo '["a", "a"]' | uv run python <environment>/play.py --moves -
```

## Python

With this folder and the repository root on `PYTHONPATH`:

```python
from dendrology_battle.env import DendrologyBattle
from interfaces import Action

game = DendrologyBattle()  # or DendrologyBattle(rom_path, versus=True)
game.reset(seed=0)  # 0 is the ROM's own seed
result = game.step(Action("a"))  # press A; returns when the game waits for input again, or is over
game.status()  # playing, won (the pine) or lost
game.view()  # what the screen shows, as JSON
game.render_png()  # the screen as a PNG; picture() gives raw RGB
saved = game.state()  # compact JSON for replays; load_state(saved) resumes exactly
```

| Name | What it is for |
|---|---|
| `step(Action("choose", 1, {"choice": 5}))` | Versus: the Ginkgo's choice, 1 to 4 for a move slot, 5 for ROOT |
| `player_view(player)` | Versus: what one side may know. It never says whether the other has chosen |
| `players_to_act()` | Whose input the game waits for. In versus, tell a player only about themselves |
| `on_frame = function` | Called with the `Emulator` after every frame, to record pictures and sound |
| `dendrology_battle.view` | `game_view(block)` and `versus_view(block, player)`, the same views as pure functions |
| `dendrology_battle.cartridge.Cartridge` | The ROM frame by frame, with its state block |
| `dendrology_battle.emulator.Emulator` | Any ROM: keys, frames, picture, sound, memory, machine states |

**In versus, never show a player `state()`, `view()` or `render_png()`.** They hold the seed, both sides' choices
and the menu that the pine is pointing at. Use `player_view`.

A replay's steps must store `state()`, not `view()`: the replay viewer draws them with `load_state`.
`state()` holds the seed and a letter for each action, and loading replays them, so it works on any computer.

## Files

- `rom/`: the game. `emulator/`: the C host and [how to put it in a task image](emulator/README.md).
- `dendrology_battle/`: `emulator.py` runs any ROM, `cartridge.py` knows this one, `view.py` turns its state into
  JSON, `env.py` is the `GameEnvironment`, and `live.py` and `server.py` with `web/` are the playable page.
- [`../browser/`](../browser/README.md): the same battle and page as plain files, without a server.
- `tests/`: `same_everywhere.json` pins every frame of two battles. Record it again when the ROM changes, as
  `test_same_everywhere.py` says.

Code is Apache-2.0. The game is CC BY-NC 4.0, with no commercial use. The emulator is mGBA, under the MPL-2.0: see
[emulator/README.md](emulator/README.md#licences).
