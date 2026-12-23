# Neapholm

Three people live on a small island, and the sea is rising. Keep them fed and dry for 24 nights, and light the ships
home: every ship brings somebody who may stay. You win with 25 people on the last morning.

![24 days on Neapholm: fields and a lighthouse go up, then a ring of dykes, and the highest tides come in around it](../../../../../docs/media/neapholm.webp)

*Played by [a search program](../baselines/keeper.py), not by a model.*

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Then run this from its root:

```bash
uv run python playtest_environments/pl/playglutamate/neapholm/environment/play.py --seed 6
```

Open <http://127.0.0.1:8000>. Every seed is another island.

## What makes it interesting

- **Nothing is hidden and nothing is random.** The tide table is right from the first day, so every loss was avoidable.
- **Low land can be saved.** The tide covers only what the water can reach. A ring of dykes keeps a field dry that lies
  well below the sea, until there is one gap. A small ring is soon safe, but 25 people need more land than it holds: push the ring out into
  the shallows, and what it closes in falls dry.
- **Everybody has one job a day, and a field needs somebody idle to tend it.** So a dyke raised today may cost
  tomorrow's breakfast. Gales wear the dykes down again, and from night 18 there is one every night.
- **The great ship** passes on night 20. A beacon of 60 timber calls in 12 people at once. They need beds and food, and
  only bring enough for a day. For our search program, a beacon made 10 of 31 good games better and 13 worse.
- **Land runs out before timber does.** Push the ring out into the sea, or put a second floor on a house.
- **The lighthouse is how the island grows.** One job on the first day lights it. Ships need the lamp, the lamp needs
  timber, and settlers need beds and food.
- **Dyker or farmer?** Three times a master comes ashore and teaches the island one of two crafts for good. You know
  from the first day who will come. The third brings back what you refused, so the question is what comes first, and
  what you do without. For our search program,
  dyker,
  farmer and carpenter are close as a first choice and forester is weaker, but each came out ahead on some islands
  (`measure.py --crafts`, 10 islands for each pair, so the numbers move from run to run). Both agents who have played it so far took forester first.

The full rules are printed by `play.py --orders ""` from `RULES` in `neapholm/text.py`. The numbers are at the top of
`neapholm/engine.py`.

## Controls

| Action | Mouse or touch | Keyboard | API name |
|---|---|---|---|
| Give a job on a tile | Click the tile, then the job | Arrow keys, then 1 to 6: each job keeps its number | `fell` `quarry` `field` `house` `dyke` `tower` with `tile` |
| Comb the beach | Button | C | `comb` |
| Light the beacon, on day 20 | Button on the card | Tab to it | `beacon` |
| Learn a craft from a master | Button on the card | Tab to it | `learn` with `craft` |
| End the day | Sleep button | Space | `sleep` |
| Rest until something needs you, on the page only, with 25 people or more | Button | Tab to it | |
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
| `POST /api/order` with `{"name": "field", "tile": "D6"}` or `{"name": "learn", "craft": "farmer"}` | `changed`, `message`, the new view, and the frames of the night |
| `POST /api/undo` with `{}` | The view one order earlier |
| `POST /api/rest` with `{}` | The view after as many quiet nights as there are |
| `POST /api/reset` with `{"seed": 7}` | The view of a new island |
| `GET /api/frame.png` | The island as a picture |

## Files

- `neapholm/engine.py`: the rules and the island maker. `env.py` wraps them, `text.py` puts them in words.
- `neapholm/scene.py`: the art, as one list of flat shapes. `picture.py` draws it with Pillow and `web/game.js` in the
  browser, so replays and the page look the same.

Everything here, art included, is original and Apache-2.0. There are no image files.
