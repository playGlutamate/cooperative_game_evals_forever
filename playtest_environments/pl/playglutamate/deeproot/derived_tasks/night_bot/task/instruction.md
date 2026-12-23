Repair a small bot until it lives through its first day and night in Deeproot, a game of blocks.

`/workspace/bot/bot.py` is a short bot that works. It cuts wood, makes a workbench and a wooden pick, and then stands
still. When it gets dark, husks come and kill it. Make it do better, in worlds that neither of you has seen.

## What counts

Four goals, each by itself, in each world:

| Goal | Reached when |
|---|---|
| `wood` | the bot has a log |
| `workbench` | it has crafted a workbench |
| `stone_tools` | it has crafted a stone pick |
| `first_night` | it is alive at the first dawn, step 760. It gets dark at step 360 |

The grader plays your bot in 40 hidden worlds, each until dawn. **You pass if the bot reaches all four goals in at least 37 of
the 40 worlds.** The bot that you get reaches the first two in most worlds, so your score counts the other two: how often the bot
makes a stone pick, and how often it is alive at dawn.

## Try it

```bash
python try.py              # ten worlds, one line for each
python try.py --seed 3     # one world: what the bot did, why it was refused, and how it ended
python try.py --worlds 50  # more worlds, before you trust it
```

`--seed` also draws `last.png`: at dusk, shortly before the end, and at the end. Look at it with `view_image`. The same view of
the end is printed in letters.

A good way to work: try ten worlds, look at one that failed, find out why, repair that, and try again. A bot that does well in
ten worlds can still fail in others.

## What you have

- `/workspace/bot/bot.py`: the bot. Only the folder `/workspace/bot` is collected. Change anything in it.
- `/workspace/GAME.md`: the rules. You need only the parts up to "Danger", and nothing about the Rootworld or two players.
- `/workspace/deeproot/blocks.py`: every block, tool and recipe. `/workspace/deeproot/engine.py` has all rules in full.
- Python 3.12 with its standard library only, and no network.

## Rules for the bot

`Bot().act(observation)` is called once for each step, and returns one action, such as
`{"name": "mine", "args": {"at": [30, 28, 31]}}`. "For programs" in `GAME.md` says what an observation holds.

The bot runs in its own process for each world and cannot import the game: copy numbers that you need into `bot.py`. It has
30 seconds for all its thinking in one world, 512 MB of memory, and cannot write files or start other processes. An answer that
is not an action becomes `wait`. If the bot raises an exception, its game ends there and keeps the goals it has reached.
`try.py` works in the same way, and shows you the exception.
