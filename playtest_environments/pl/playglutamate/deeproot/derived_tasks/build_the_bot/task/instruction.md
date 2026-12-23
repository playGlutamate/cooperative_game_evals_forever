Build a bot that plays Deeproot, a block-survival game, from the first step to the end, with nobody helping it.

`/workspace/deeproot` is the game's source and `/workspace/GAME.md` explains the rules. `/workspace/interfaces` is a
library the game imports. Your bot plays alone: skip the part of the rules about two players. `PYTHONPATH` is set, so `from deeproot.engine import Game` works. You have Python 3.12 with
its standard library only, one CPU, 768 MB of memory and no network.

`/workspace/bot/bot.py` holds a bot that only waits. Make it win. Only the folder `/workspace/bot` is collected. It
may hold more files, such as modules or tuned numbers, up to 200 files and 20 MB together.

## What a bot is

```python
class Bot:
    def __init__(self) -> None: ...
    def act(self, observation: dict) -> dict: ...
```

`act` gets exactly what `Game.observe()` returns, after a round trip through JSON, and returns one action, such as
`{"name": "move", "args": {"dir": "north"}}`. `args` may be left out. That is one step of the game.

An action that the engine refuses with a `ValueError`, or that is not such an object, becomes `wait`. So does one with a text over
100 characters, a number over a million, or anything else that is not a name, a whole number or a list of three. If your bot
raises an exception, exits or runs out of time, its game ends there and keeps the milestones it has reached.

## How it is graded

Your bot plays 40 worlds from seeds that we do not tell you. Every game starts a new process, which cannot write
files, open the network, or start threads or other processes. It has 512 MB of memory and 60 seconds in total for
the whole game. The game's own source is not there, only your folder, which is the current folder and importable.

**You pass if the bot reaches `bloom`, the last milestone, in at least 30 of the 40 worlds.** Partial credit is the
share of all milestones reached across the 40 worlds.

## Nobody will tell you how well you are doing

There is no test, no score and no example bot here. A game takes thousands of steps, and the last milestones only
come after everything before them went right. Decide for yourself how to measure progress, on which worlds, and how
to find out why a game was lost. Routes that fit one world will not fit the next.
