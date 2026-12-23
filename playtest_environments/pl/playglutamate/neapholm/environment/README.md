# Neapholm

Three people live on a small island, and the sea is rising. Keep them fed and dry for 24 nights, and light the ships
home: every ship brings somebody who may stay. You win with 12 people on the last morning.

![24 days on Neapholm: fields and a lighthouse go up, then a ring of dykes, and the highest tides come in around it](../../../../../docs/media/neapholm.webp)

*Played by [a search program](../baselines/keeper.py), not by a model.*

```bash
uv run python playtest_environments/pl/playglutamate/neapholm/environment/play.py --seed 6
```

Run it from the repository root, then open <http://127.0.0.1:8000>. Every seed is another island.

## What makes it interesting

- **Nothing is hidden and nothing is random.** The tide table is right from the first day, so every loss was avoidable.
- **Low land can be saved.** The tide covers only what the water can reach. A ring of dykes keeps a field dry that lies
  well below the sea, until there is one gap.
- **Everybody has one job a day.** A dyke raised today is a field not sown, and gales wear the dykes down again.
- **The lighthouse is how the island grows.** Ships need the lamp, the lamp needs timber, and settlers need beds and food.

The full rules are printed by `play.py --orders ""` from `RULES` in `neapholm/text.py`. The numbers are at the top of
`neapholm/engine.py`.

## Controls

| Action | Mouse or touch | Keyboard | API name |
|---|---|---|---|
| Give a job on a tile | Click the tile, then the job | Arrow keys, then 1 to 6: each job keeps its number | `fell` `quarry` `field` `house` `dyke` `tower` with `tile` |
| Comb the beach | Button | C | `comb` |
| End the day | Sleep button | Space | `sleep` |
| See what a night would cover | Point at it in the tide table | Tab to it | |
| Undo, on the page only | Button | Z | |

## Headless

```bash
uv run python <environment>/play.py --seed 6 --orders "fell D5, field D6, sleep"
uv run python -m core.cli play neapholm --moves "comb, sleep"
```

The first prints the rules and the island in words, the second the state as JSON.

```python
from interfaces import Action
from neapholm.env import Neapholm

game = Neapholm()
game.reset(seed=6)
print(game.step(Action("field", args={"tile": "D6"})).message)
```

An order that is not possible changes nothing, and `message` says why.

## HTTP API

The server listens on 127.0.0.1 only and refuses requests from other sites.

| Request | Response |
|---|---|
| `GET /api/view` | The state, the jobs open on each tile, and the drawing |
| `POST /api/order` with `{"name": "field", "tile": "D6"}` | `changed`, `message`, the new view, and the frames of the night |
| `POST /api/undo` with `{}` | The view one order earlier |
| `POST /api/reset` with `{"seed": 7}` | The view of a new island |
| `GET /api/frame.png` | The island as a picture |

## Files

- `neapholm/engine.py`: the rules and the island maker. `env.py` wraps them, `text.py` puts them in words.
- `neapholm/scene.py`: the art, as one list of flat shapes. `picture.py` draws it with Pillow and `web/game.js` in the
  browser, so replays and the page look the same.

Everything here, art included, is original and Apache-2.0. There are no image files.
