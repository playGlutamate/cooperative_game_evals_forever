# Perihelion

Throw one comet. Let gravity carry it through every ring.

![One launch threads all five rings of the third level](../../../../../docs/media/perihelion.gif)

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Then run this from its root:

```bash
uv run python playtest_environments/pl/playglutamate/perihelion/page/play.py
```

Open <http://127.0.0.1:8000>. `--level 3` starts at the third level and `--port`
picks another port.

## Rules

- You choose an angle and a power, and cannot steer afterwards.
- Every planet pulls the comet with `mass / distance²`. Moons ride their orbit, starting from the same place each time.
- One flight has to thread **all** rings, in any order. That clears the level. Clearing the third level wins.
- A flight ends early if it hits something, drifts more than 500 units outside the picture, or lasts 24 seconds.

There is no randomness and no limit on launches. The colour of the trail is the comet's speed, from slow blue to fast
orange.

## The daily level

The **Daily** button opens one more level, the same for everybody on that date. Throw as often as you like until you thread
every ring. Then **Share result** gives you a few lines to paste into a chat: how many launches you needed and how many rings
each one threaded, but not how. [How the days are made](../page/README.md).

## Levels by players

The **Levels** button shows every level that somebody sent in, with their name. Yours can be next: it is
[one text file](../community_levels/README.md), and a program helps you to place the rings.

**Make your own**, in the same window, needs no file at all. Move planets and rings until you win, then share a link: the whole
level is in the address, after `#`, so no server keeps it. A level that comes by link is read as strictly as a file, but nobody has
looked at it.

## Controls

| Action | Mouse or touch | Keyboard |
|---|---|---|
| Aim | Drag anywhere. The dots show how the flight begins | Arrow keys, with Shift for tenths |
| Launch | Let go, or tap the comet. Go back to where the drag began to cancel | Space |
| Fast forward | Hold during a flight. A new drag starts the next throw at once | Hold Space |
| Next level | Button | Enter |
| Save the last flight as a video, with sound | Button | S |
| Restart, sound | Buttons | R, M |

## Headless

```bash
uv run python <environment>/play.py --launch="0,50 45,20"                     # angle,power pairs; prints the state
uv run python <environment>/play.py --level 3 --launch="0,50" --gif out.gif   # and films them
```

From Python, use `PerihelionEnv` in `perihelion/env.py`. Its actions are `left`, `right`, `up` and `down` to aim,
`launch` (which also takes `angle` and `power` in `args`), `next` and `restart`.

The local server answers `GET /api/state`, `GET /api/frame.png`, `POST /api/reset` and `POST /api/step`:

```bash
curl -d '{"name": "launch", "args": {"angle": 10, "power": 40}}' http://127.0.0.1:8000/api/step
```

## Tasks

- [`by_eye`](../derived_tasks/by_eye): clear all three levels from pictures alone.
- [`dark_planet`](../derived_tasks/dark_planet): find a planet nobody can see, then use its gravity.
- [`draw_a_heart`](../derived_tasks/draw_a_heart): design a solar system whose gravity draws a heart. Beat the record.

## Add a level

Levels are small JSON files in `levels/`, in a picture 1600 wide and 900 high, with y growing downwards. A body has a
`mass`, a `radius` and a `look` from `perihelion/render.py`, and either a place or an `orbit`. A ring is `[x, y, radius]`.
The easiest way to a level that can be won is to find a flight you like first, then put the rings on it.

New levels change what every task in this environment plays, so add them together with a new task.

## Exactness

Flights are the same to the last digit on every machine. `perihelion/physics.py` uses only operations that the
floating point standard fixes, and has its own sine and cosine.

## License

Code is Apache-2.0. All pictures and sounds are made by that code, so they are Apache-2.0 too.
