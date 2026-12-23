# Carrot Count Sheep, level 1

Push the numbered sheep into the pen in the order 3, 2, 1, then walk in yourself.

```bash
uv run python playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/play.py
```

Run it from the repository root, then open <http://127.0.0.1:8000>. Use `--port` for another port.

## Rules

- The carrot moves one tile up, down, left or right. Walls and water block carrots and sheep.
- Walking into a sheep pushes it, along with any sheep lined up behind it.
- If the line is blocked and has at least two sheep, the last two merge into one with the sum of their numbers.
  A single blocked sheep does not move.
- The pen accepts only the next number in the countdown. Any other sheep in the pen loses the level.
- The carrot can enter the pen only after the countdown is finished. That wins.
- With several carrots, each one is as solid as a wall to the others and to sheep.

The level has no randomness. The shortest win takes 21 moves.

After a win, the page ranks your moves beside the shortest solution and every model with a posted win of
[`basic_play_test`](../derived_tasks/basic_play_test). Post an attempt there and its model joins the list.
**Watch** plays an attempt on the board and shows the playtest note that the agent wrote.

## Controls

| Action | Keyboard | Mouse or touch | API name |
|---|---|---|---|
| Move | Arrow keys or WASD | Click a tile directly above, below, left or right of the carrot, or swipe on the board | `up` `down` `left` `right` |
| Undo | Z | Undo button | `undo` |
| Restart | R | Restart button | `restart` |

Clicks on any other tile do nothing. `moves` counts every action, including undos and blocked moves. The page's
Restart starts a fresh game through `/api/reset`, which sets the count to 0. The `restart` action keeps counting.

## Headless

```bash
uv run python <environment>/play.py --moves URURRRULULDDLULLDRRURDD
echo '["up", {"name": "right", "player": 0}]' | uv run python <environment>/play.py --moves -
```

Both print the final state as JSON. Letters are `U D L R`, `Z` for undo and `X` for restart. From Python, use
`CarrotCountSheepEnv` in `carrot_count_sheep/env.py`.

With this folder and the repository root on `PYTHONPATH`, `python -m carrot_count_sheep` does the same as
`play.py`, and `python -m carrot_count_sheep.server` starts only the server.

## HTTP API

The server listens on 127.0.0.1 only, runs one shared game and refuses requests from other sites.

| Request | Response |
|---|---|
| `GET /api/state` | The state |
| `POST /api/step` with `{"name": "up", "player": 0}` | `{"state": ..., "changed": true}` |
| `POST /api/reset` | The starting state |
| `GET /api/frame.png` | The state as a picture |
| `GET /api/level` | The title and author from the level file, empty for level 1 |
| `GET /api/attempts` | The shortest win, and each model's best posted win with its states and note |

```bash
curl -d '{"name": "up"}' http://127.0.0.1:8000/api/step
```

Errors are `{"error": "..."}` with a 4xx status. The state looks like this:

```json
{"grid": ["########", "~~~...~~"], "sheep": [[5, 2, 2]], "players": [[2, 5]], "countdown": 3,
 "next_needed": 3, "penned": [], "status": "playing", "moves": 0}
```

Positions are `[column, row]` from the top left, and each sheep adds its number. In `grid`, `#` is wall, `~` is
water, `.` is floor and `P` is the pen. `status` is `playing`, `won` or `lost`. The example grid is shortened.

## Files

- `carrot_count_sheep/engine.py`: the rules. `env.py` adds undo, restart and saved states.
- `carrot_count_sheep/attempts.py`: what the page compares you with after a win.
- `carrot_count_sheep/render.py` and `web/render.js`: the same picture in Python and in a browser canvas.
- `levels/level_01.txt`: the level.

Code is Apache-2.0. The art is CC BY-NC 4.0, with no commercial use: see [assets/LICENSE.md](assets/LICENSE.md).
