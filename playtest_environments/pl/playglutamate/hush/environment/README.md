# HUSH

Four stations, one submarine, and a beast that hunts by sound. Pick up three stranded divers in a dark sea cave and
get out before the air is gone.

![A scripted crew slips past the beast](../../../../../docs/media/hush.webp)

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Then run this from its root:

```bash
uv run python playtest_environments/pl/playglutamate/hush/environment/play.py
```

Open <http://127.0.0.1:8000>. **Watch one first** plays a scripted dive with
everything visible. **Play all four stations** gives you every screen and hides what a crew cannot know. When the dive
is over, the page can show it again with the beast.

## Alone, with three mates

![At the helm after a bite: Sonar, Chart and Engine each say what they see](../../../../../docs/media/hush_alone.webp)

**Join a crew** gives you one station. Three scripted mates have the others, with no model and no network. Each one sees
its own screen, calls out what is on it, and does what you ask: a ping, a decoy, another gear. They find the way and
warn you, but they do not decide what to do about the beast. If you only follow them, it gets you in round 12.

Nobody cheats: a mate gets the same screen as a person at that station, and learns the rest from what is said aloud. So
Chart plans through a tunnel that has collapsed until Helm or a ping tells it. After the dive you see what was really
down there.

## Two caves

- **The Cave**: three decoys, and a beast asleep in the middle.
- **The Kettle**: no decoys. About every fifth round two vents roar, as loud as a decoy, and the beast goes to the nearer one.
  Chart sees where they are, and Engine when they roar. A crew that times its noise, and listens when the beat changes, gets out without a bite.

![The vents roar, the beast looks into the left one, and the submarine slips by below](../../../../../docs/media/hush_kettle.webp)

You pick the cave when you join a crew, alone or with friends. The tasks and "Play all four stations" use The Cave.

## Play with friends

Two to four people, each on their own phone or in their own browser window:

```bash
uv run python playtest_environments/pl/playglutamate/hush/environment/play.py --crew
```

![Four phones in one dive: Sonar, Chart, Engine and Helm each show something else](../../../../../docs/media/hush_crew.webp)

Open the link that it prints, and let the others scan the picture. They must be in the same network, such as your Wi-Fi.
Everybody sees only their own station, so talk. All plan at the same time, and the round runs when all four stations are
ready. With fewer than four people, some take two stations. After the dive, every phone shows what was really down there.

- Only people with the link can join. `--local` keeps the game on this machine, for several browser windows.
- The connection is not encrypted, so use a network that you trust.
- So far this was tried in browsers on one Linux machine, not yet with real phones, Windows or macOS. If it fails for you, please
  [say so](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml).
- If someone drops out, their station can be taken over after about 20 seconds. Reloading the page keeps your place.

### With an AI as one of the crew

An agent of your own, such as Codex, can take a free station. Run `uv sync --all-extras` once, start a crew as above, then:

```bash
uv run python playtest_environments/pl/playglutamate/hush/environment/play.py --crew-mate "<the invitation link>" --station chart
```

![A scripted crew mate tells a player where to steer, and lures the beast away](../../../../../docs/media/hush_mate.webp)

*Recorded with a script in the seat, not a model.*

It prints an address for your agent and what to tell it. The agent sees only its own station, as everybody does.
**Whoever connects an agent pays for it, on their own account. No real model has been tried yet**, only a script.

- **Start the agent in an empty folder, and do not let it run commands or read files.** What other people write reaches it.
- To make that safer, only small numbers and common words of the dive pass between people and the agent, in both directions.
  Everything else becomes `…`. The list is in `crew/words.py`. It makes a trick or a leak hard, not impossible.
- Everybody sees that it is an AI, and that what they write goes to its owner's agent. The label is only as honest as the
  program that joins: someone could write another one that hides it.
- A person can take over its station at any time. If the agent is silent for 90 seconds, the station is free again.

## Stations

Each round they act in this order. Then the submarine moves, the sounds spread, and the beast answers.

| Station | Only it sees | It decides |
|---|---|---|
| Sonar | Where the beast is, as well as the engine noise allows | Whether to ping |
| Chart | An old map: rock, divers, the way out | Whether to fire a decoy, and which way |
| Engine | Air, battery, hull | The gear |
| Helm | The position, and the four cells around it | The course |

## Rules

| Gear | Steps, at most | Loudness | Battery | What Sonar hears next round |
|---|---|---|---|---|
| Silent | 1 | 2 | 0 | The exact place of the beast, and its mood |
| Cruise | 3 | 6 | 1 | A rough direction |
| Sprint | 5 | 10 | 3 | Nothing |

- There are 22 rounds of air, 20 battery and 3 decoys. Staying put is silent and free.
- The beast hears a sound if its distance, counted in steps, is at most the loudness. A ping has 10, a diver coming
  aboard 16, a decoy 16, and a bump into rock 8.
- The first sound wakes it. Then it swims up to 6 steps a round to the place of the sound that is loudest where it is.
  When it finds nothing, it searches for a round, swims home at 2 steps a round and sleeps.
- A bite costs one of two hull plates and keeps the beast busy for 3 rounds. If the submarine still shares its cell when
  it next swims, it bites again. The second bite sinks the submarine.
- Some rock fell after the chart was drawn. A ping shows the real rock up to 4 cells away. The helm sees only the next cell.
- A decoy flies straight until rock stops it, at most 8 cells, and rings for two rounds.
- With all three divers aboard, reaching the way out wins.

There is no randomness.

## Controls

| Action | Keyboard | Mouse or touch |
|---|---|---|
| Plot a course | Arrow keys, Backspace | Arrows, or the cell next to the end of the course |
| Gear | 1, 2, 3 | Buttons |
| Ping | P | Button |
| Decoy | | Arrows on the Chart card |
| Go | Enter | Button |
| Mute | M | Button |

While you plan a round, a dashed diamond shows how far each sound will carry. The beast hears it if it is inside. After a
quiet round you hear the beast breathe, on the side where it is, so headphones help.

`?mates`, `?watch` and `?dive` after the address start one directly.

## Headless

```bash
echo '["listen", "hold", "cruise", {"name": "steer", "args": {"course": ["down", "right"]}}]' \
  | uv run python <environment>/play.py --orders -
```

This prints the final state as JSON. The orders are `ping` and `listen`, then `hold` or `decoy_up`, `decoy_down`,
`decoy_left`, `decoy_right`, then `silent`, `cruise` or `sprint`, then `steer`. From Python, use `HushEnv` in
`hush/env.py`. An order that is out of turn or impossible changes nothing and says why.

Without `--crew`, the server listens on 127.0.0.1 only. `GET /api/state`, `POST /api/step` with `{"name": ..., "args": {...}}`,
`POST /api/reset`, `GET /api/demo` and `GET /api/frame.png` are all it has.

## Files

- `hush/engine.py`: the rules. `hush/screens.py`: what each station sees. `hush/env.py`: orders and saved states.
- `web/render.js` draws the cave, with no picture files. `hush/render.py` is a simpler still picture for GIFs.
- `web/sound.js` makes every sound in the browser. There are no sound files.
- `crew/`: the game for several people. `room.py` decides who may know what, and `server.py` who may come aboard.
  `mate.py` seats an agent. `scripted.py` holds the three mates of a dive alone, `alone.py` runs it and `page.py` serves it.
- `crew/ending.py`: how a dive ended, and what gave the crew away, read from its log.
- `crew/cave.py` and `crew/caves/`: the caves for a crew, and the rule about vents.
- `levels/the_cave.txt`: the level. `web/demo.json`: the scripted dive.

Code, art and sound are Apache-2.0. All of the art and sound is made by the code in this folder.
