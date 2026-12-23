Build a bot that plays Wickerwood, a deck-building roguelike, from the first floor to the last, with nobody helping it.

`/workspace/wickerwood` is the game's source. `RULES` in `wickerwood/text.py` explains it in words, and `cards.py` holds
every card, foe and charm. `PYTHONPATH` is set, so `from wickerwood.engine import Game` works. You have Python 3.12 with
its standard library only, one CPU, 768 MB of memory and no network.

`/workspace/bot/bot.py` holds a bot that always takes the last option. Make it win. Only the folder `/workspace/bot` is
collected. It may hold more files, such as modules or tuned numbers, up to 200 files and 20 MB together.

## What a bot is

```python
class Bot:
    def __init__(self) -> None: ...
    def act(self, seen: dict) -> int: ...
```

`act` gets what `observe(game)` in `/workspace/watching.py` returns, after a round trip through JSON. It holds all that a
person playing would know, but neither the seed nor the order of the cards still to be drawn. `seen["options"]` is the
list of everything that can be done now. Return the number of one of them, counted from 1.

An answer that is not such a number becomes the last option. If your bot raises an exception, exits or runs out of
time, its walk ends there and keeps the floors it has cleared.

## How it is graded

Your bot walks through 60 woods from seeds that we do not tell you, one new process for each. The process cannot write
files, open the network, or start threads or other processes. It has 512 MB of memory and 60 seconds in total for the whole
wood. Only your folder is there. It is the current folder and importable, and **the game's source is not there**: if your
bot needs any of it, put a copy into your folder.

**You pass if the bot beats the Feller, on floor 20, in at least 42 of the 60 woods.** For partial credit, half
of the reward is the share of all floors cleared, and the other half the share of woods won.

## Nobody will tell you how well you are doing

There is no test, no score and no example bot here. Chance decides a lot in one wood, so a few walks say little. Decide
for yourself how to measure a bot, on how many woods, and how to find out why a walk was lost: the fight that kills a
walker is often lost many floors earlier.
