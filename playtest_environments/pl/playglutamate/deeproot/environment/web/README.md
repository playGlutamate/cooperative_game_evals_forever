# The Deeproot film player

Plays a recorded run (`deeproot-film/1`) in 3D in the browser. It draws only what the film says and knows no game rules.

```bash
cd playtest_environments/pl/playglutamate/deeproot/environment/web
# A real run: the reference bot wins on seed 23.
python3 film_page.py ../films/first_win.json /tmp/run.html --note "Reference bot, before any training"

# SYNTHETIC: scripted, no bot played it.
python3 synthetic_film.py /tmp/demo.json
python3 film_page.py /tmp/demo.json /tmp/demo.html
```

Each page holds the player and its film. Open it from disk; it needs no server and loads nothing from the network.
Opening `index.html` itself asks for a film file. The browser needs WebGL 2.

## Watching

| Action | Keyboard | Mouse or touch |
|---|---|---|
| Play, pause | Space or K | Play |
| Three seconds back, forward | Left, Right | The bar; diamonds are milestones |
| Look around | | Drag; scroll or pinch to zoom |
| Give the camera back | D | Director |
| Short version, or every step | L | Short cut, Every step |
| Speed | S | 1× |

The short version runs about a minute and a half, whatever the length of the run: it slows down for milestones and
fights and races through the rest. When the keeper digs where no camera fits, the island is cut open.

If the system asks for reduced motion, cameras stand still, particles and wind are off, and nothing moves until Play.

Options in the address: `?play` starts at once, `?at=42` opens at a second, `?every` shows every step, `?sharp` keeps
full resolution on a slow machine, `?bare` hides the controls.

## Live

```bash
uv run python live.py --seed 3                                  # play it yourself
uv run python live.py --seed 3 --bot ../../reference_bot/bot.py   # watch a bot
uv run python live.py --seed 3 --together                         # play with our bot beside you
```

Then open <http://127.0.0.1:8000>. Time stands still until you act: every action is one step. Press H for the keys;
a phone-sized or touch screen gets buttons. **Film** shows the run so far with the director's cuts, and `/film.json`
is the film itself. A reload goes on with the same game.

A bot is a Python file with a class `Bot` whose `act(observation)` returns `{"name": ..., "args": {...}}`. It runs as
ordinary code on your machine, so only open bots you trust. The server listens on this machine only.

| Request | Answer |
|---|---|
| `GET /api/state` | The whole film so far, the rules the page needs, and the news |
| `GET /api/film` | The page of the film so far, the same as `/film` |
| `POST /api/step` with `{"name": "move", "args": {"dir": "east"}}` | The new frame, and the news |
| `POST /api/bot` with `{"steps": 4}` | Up to 40 steps by the bot |
| `POST /api/new` with `{"seed": 3, "together": true}` | A new game; without a seed, any; without `together`, alone or in company as before |

## Play with the bot

"Play with the bot" on the first card starts a world for two. The second keeper gathers, digs and fights near you, and leaves
the first of everything to you for a while. A line says what it is doing, and its short words appear as speech bubbles.

| You say | Key | The bot |
|---|---|---|
| Come here | Z | Comes, and stays beside you |
| Wait here | N | Stands still |
| Go on | M | Works on its own plan again, and may take the firsts. At the heartroot: it cuts the last gall |
| You hold, I strike | | Holds the heartroot in the fight, and you have the sword |
| I hold, you strike | | Strikes, and you hold the root when it calls. This is how it starts, as it goes far better |

Before the first dusk it calls you, digs a shelter for two and closes it behind you. Follow it down the stair, and let time pass until
the morning.

**Hold the root** is G or the yellow button. **Let time pass** waits until you act, something happens or you are hurt: like all time here,
the bot's stands still while you do nothing. If one of you falls, the game ends for both.

The words travel in the game's own `say`, so they are in the film too. The bot is `../../reference_bot/partner.py`, and its README says how much
it helps. Without that file the button is not there.

## Playtests

An AI player of [playtester](../../../../../../playtester/README.md) gets this same live page: its picture, hints, bag and recipes. From the
folder above this one:

```bash
uv run playtester fun --length short        # plays, thinks aloud, is judged, and ends with suggestions. It says the cost and asks
uv run playtester run --agent random        # free
uv run python web/playtest_film.py .playtester/runs/<run> --page run.html --by "who played"
```

- `playtest.py` serves the page and turns one action, such as "dig down 3 blocks", into the game's own steps. It stops early when the player is
  hurt or the night begins or ends, and never walks over a drop that wounds. `playtest.js` offers the actions to the player.
- `playtest_film.py` plays the steps of a run again and writes a film. The steps stand in the run's `transcript.jsonl`, under `state`.
- The page draws only what is new, without wind and particles, since a machine without a graphics card needs long for each picture.
- All runs play seed 7, so one can be compared with the next. The settings and both goals are in `../playtester.toml`.

## Watch it learn while it trains

```bash
uv run python -m core.cli train deeproot
```

The trainer writes a folder, which [TRAINING.md](../../reference_bot/TRAINING.md) describes, and `training_page.py` shows it. The page
only reads, so open it before the training, in the middle or after it: `python3 training_page.py FOLDER --port 8000`, or
`--html FILE` for one file to keep, with the films of the first and the last round.

- **The two films** are the same world before training and after the newest round, on one clock. After each round
  the newest bot takes over at the step where the films are. Click a point of the curve for the film of that round.
- **Worlds won** is the measure: the bot after each round, on worlds that training never plays. The last test, on other worlds, stands
  below it.
- **The plan**, if the trainer writes one: what the newest bot wants, in its order. Wishes that changed places glide there. The curve then
  shows the milestones reached, as such a bot wins late.
- **The small keepers** are the versions of the bot that this round tries. Each runs in as soon as it is measured, to where it got:
  fights won, or milestones reached on average. Some are measured twice, and then move on. These are results in training. When all are there, the best get a golden leaf.

The page draws at most 30 pictures a second. Without a graphics card, where drawing would take the processor from the training, it
draws only as often as fits into a fifth of one core until the training has ended. With reduced motion, nothing moves until Play films.

## Watch it learn

```bash
uv run python -m core.cli replay deeproot --learn
```

This plays the three recorded runs of seed 4242 again (`../films/seed4242_*.actions.json`) and opens them side by side, with
the numbers from `reference_bot/training/`. Add `--html FILE` for one file to share. For other runs:

`learn_page.py` puts up to three runs of one world side by side on one clock, with the learning curve and the last test:

```bash
python3 learn_page.py /tmp/learn.html --zero zero.json --hand hand.json --trained trained.json \
    --curve training/curve.json --comparison training/comparison.json
```

Every part may be left out. Its place then stays empty and says so. Synthetic films, and films of different worlds, are
refused. The page works out from the films until which step the bots do exactly the same.

## Watch an attempt

`core.cli replay <folder of a rollout>` shows an attempt at `first_night`, `down_to_the_roots`, `build_the_bot`, `fix_the_bot`,
`night_bot` or `two_bots_one_world` in this player. Beside the film stand the result and each call with its answer, or how every game of the bot
went. A click on a call goes to its first step; `N` and `P` go to the next and the previous call.

`attempt_page.py` makes these pages for the tasks' `watch/page.py`. It plays the recorded actions again and makes every call of the
transcript once more, in order to know which steps belong to which call. If that does not lead to what the grader recorded, there
is no page.

The other tasks have pages of their own, all in the frame of `answer_page.py` and `answer.html`: `where_was_this` draws the view from
each answered place beside the photo, `what_went_wrong` shows both orders, `draw_the_world` the wrong pixels, and `twelve_wells` the
village with what each keeper heard. The answers come from the folder `shown/`, which the grader writes.

## Two keepers

A film with `"player_count": 2` shows both. Far apart, each has half of the screen; close together, they share one picture.
The page plans these changes from the distance between them. While one of them holds the heartroot, light runs from the root to
the holder and to the worm, and the worm's shell stands open. The bar at the top is the worm's health, as the film gives it, and
a red line counts how often both reached for the root in the same step. Keepers on the same block are drawn side by side. The first keeper has two leaves on the hood, the second a bud.

What they say appears beside them, with the bots' own short word in small letters below: "Hold it now!" is `now`. Words that
come too fast wait up to two seconds, or are left out. `src/duo.js` has the list, and unknown words appear as they were said.

```bash
uv run python -m core.cli replay deeproot --pair
```

This plays two recorded runs of seed 4242 again, by the pair that talks and by the pair that ignores each other, and lets you
choose. The table comes from `reference_bot/training/pair/comparison.json`. `pair_page.py` makes the page and `src/pair.js` fills it.

## What is decoration

The light from the heartroot to the worm, the rocky underside, the faint light around the keeper underground, clouds,
blades of grass, the flowers that open after the bloom, the scarf and all particles are added by the player. They are
not in the film and mean nothing in the game.

## The film

A run is one JSON file, so the player needs no rules and no world generation:

```jsonc
{
  "schema": "deeproot-film/1",
  "seed": 7,
  "size": [64, 48, 64],                 // x, y (up), z
  "palette": ["air", "dirt", "grass"],  // block names; index = id
  "blocks": [[0, 5120], [1, 300]],      // start world, run-length [id, count], order: y, then z, then x fastest
  "frames": [{
    "step": 0, "day": 0.25,             // day: 0 midnight, 0.5 noon
    "player": {"pos": [x, y, z], "yaw": 0, "pitch": 0, "health": 20, "food": 20, "held": "wood_axe", "act": "mine"},
    "mobs": [{"id": 3, "kind": "husk", "pos": [x, y, z], "yaw": 0, "health": 8, "act": "walk"}],
    "set": [[x, y, z, id]],             // blocks changed since the frame before
    "inventory": {"log": 3},            // only when it changed
    "events": [{"kind": "milestone", "name": "wood"}]
  }],
  "result": {"status": "won", "steps": 5120, "milestones": ["wood"]}
}
```

## How far the hints lead

```bash
uv run python obey.py --seeds 1-10          # needs Node with Playwright, some minutes
uv run python obey.py --seeds 3 --log       # every hint of one game
uv run python obey.py --together            # with the bot beside it
```

A script plays the real page and does what the hint says, word for word. It walks around things and turns to look for
what it does not see, keeps out of the glowing ember and strikes back when told. It knows no recipe and not where things lie. Ten worlds, 9001 to
9010, were set aside before the hints were mended with others. The same script played them on the page before and after:

| Reached in ten worlds | Before | After |
|---|---|---|
| Stone tools | 10 | 10 |
| First night | 9 | 10 |
| First ingot | 8 | 10 |
| Iron armour | 0 | 10 |
| The Rootworld | 0 | 10 |
| The worm dead, and the tree in bloom | 0 | 10 |

Ten of ten was luck, too: of the next twenty worlds, 9011 to 9030, it won 14. After later changes to the hints, made for two
players, it wins seven of the same ten and again 14 of the twenty. So expect about seven of ten. The old hints stopped
at "Craft an iron helm, plate and boots", and the script does not work out for itself what that takes. A person would. So
this measures the hints, and not how a person fares.

With the bot beside it, in the worlds 9101 to 9110, also set aside beforehand:

| Reached in ten worlds, together | Before | After |
|---|---|---|
| Stone tools | 10 | 10 |
| First night | 7 | 8 |
| First ingot | 7 | 8 |
| Iron armour for both | 4 | 7 |
| The Rootworld | 4 | 7 |
| The worm dead, and the tree in bloom | 0 | 5 |

Of twenty more, 9111 to 9130, it won 14 together. For two the game is harder: one fall ends it for both.

## Files

- `synthetic_film.py`: writes the scripted film. Its `"synthetic": true` puts a badge on the page, which stays visible.
  Some seeds leave the script no path and stop with an error; 3, 5 and 7 work.
- `film_page.py`: packs a film and the player into one file.
- `recorded_runs.py`: plays the recorded runs of seed 4242 again, for `learn_page.py` and `pair_page.py`.
- `src/film.js` reads films, `world.js` holds blocks, light and meshes, `shaders.js` and `renderer.js` draw,
  `actors.js` poses bodies, `particles.js`, `director.js` plans cuts and cameras, `player.js` plays films, `duo.js` films with two keepers, `live.js` live
  games, `hints.js` says in them what to do next, and `start.js` picks one.
- `live.py`: the server for live games.
- `playtest.py`, `playtest.js`, `playtest_film.py`: AI players on the live page, and films of what they did, see "Playtests".
- `obey.py`: plays live games by doing what the hints say, see below.
- `src/art.js`: every texture, drawn by code. A block name it does not know gets a look derived from the name.

No libraries and no image files. Code and the art it draws are Apache-2.0.

`docs/media/deeproot_*` shows that real run: seed 23, the reference bot with numbers set by hand, before any training.
`deeproot_learning.webp` shows three real runs on seed 4242, which was fixed before anybody had seen it played. It cuts from
the two lost fights to the trained bot's later win. `deeproot_pair.webp` shows a part of each of the two recorded pair runs, the
talking one from step 1,411 to its win over the worm and the other from step 1,499, at the pace of the short version.
