Write a bot that wins Deeproot, a block-survival game, on islands where the rules are not the ones in the book. Every island has rules of
its own, and nobody tells the bot what they are. It has to find them out while it plays.

`/workspace/GAME.md` explains the normal game, and `/workspace/deeproot` is its source. Your bot plays alone: skip the part about two
players. `/workspace/island.py` is the strange game. You have Python 3.12 with its standard library only, one CPU, 768 MB of memory
and no network.

`/workspace/bot` holds a bot that wins the normal game most of the time. `bot/bot.py` is what gets started, and `bot/skills.py` finds ways,
digs, hunts and fights. On strange islands it hardly gets anywhere. Make it win there. Change whatever you like in that folder. Only
`/workspace/bot` is collected, up to 200 files and 20 MB together.

## What differs from island to island

- **Recipes.** What goes into each thing, and how much of it. The table below has everything that is possible.
- **Picks.** Coal and iron ore need a wooden pick or a stone one. Deeprock and galls need a stone pick or an iron one.
- **Food.** Each food fills by 2 to 8. But one of `berry`, `meat` and `glowcap` does not feed at all and costs 4 health.
- **Dusk** comes between 0.62 and 0.85 of the day (`day` in the observation), and not at 0.75.

Everything else is as in the normal game: the world, the creatures, where each thing is made, and how many you get of it.

| Item | Main material | Second material |
|---|---|---|
| `plank` | 1 to 2 `log` | none |
| `workbench` | 3 to 8 of `plank` or `log` | none |
| `wood_pick`, `wood_axe` | 2 to 6 of `plank` or `log` | in half of all cases, 1 to 3 of `plank`, `log` or `dirt` |
| `stone_pick`, `stone_axe`, `stone_sword` | 2 to 6 `stone` | in 8 of 10 cases, 1 to 3 of `plank`, `log` or `dirt` |
| `furnace` | 6 to 14 `stone` | in half of all cases, 1 to 4 of `plank`, `log` or `dirt` |
| `torch` | 1 `coal` | 1 to 2 of `log` or `plank` |
| `cooked_meat` | 1 `meat` | 1 to 2 of `coal`, `log` or `plank` |
| `ingot` | 1 `iron_ore` | 1 to 2 of `coal`, `log` or `plank` |
| `iron_pick`, `iron_sword`, `iron_helm`, `iron_plate`, `iron_boots` | 3 to 7 `ingot` | in 6 of 10 cases, 1 to 3 of `stone`, `plank`, `log`, `coal` or `dirt` |

"Of `plank` or `log`" means one of them, never a mix. The second material is never the same as the main one. Each island is drawn at random
from these ranges, every number in a range is equally likely, and one recipe says nothing about another.

## Crafting

A craft says what the bot puts in: `{"name": "craft", "args": {"item": "stone_pick", "use": {"stone": 4, "log": 1}}}`.

- With the right materials and at least enough of each, it works. **Everything that was put in is used up**, also what was too much.
- Otherwise it is spoiled, and **everything that was put in is lost as well**. `message` in the next observation then says why, for example
  `stone_pick spoiled: log has no place in it, too little stone, something is missing`. `X has no place in it` means that this item takes
  no X here. `too little X` means that it does, but more. `something is missing` means that it also takes a material that was not put in.
- If the bot does not have what it wants to put in, or stands too far from the workbench or furnace, `message` says so and nothing is lost.

After a try with a pick that cannot cut a block, `message` is for example `iron_ore: your pick is too weak`. After bad food it is
`the berry made you ill`.

## What a bot is

```python
class Bot:
    def __init__(self) -> None: ...
    def act(self, observation: dict) -> dict: ...
```

`act` gets exactly what `Island.observe()` returns, after a round trip through JSON, and returns one action, which is one step of the game.
An action that the game refuses with a `ValueError`, or that is no plain, small action, becomes `wait`. If the bot raises an exception,
exits or runs out of time, its game ends there and keeps the milestones it has reached.

## How it is graded

The bot plays 40 islands that we do not tell you. Every game starts a new process, which cannot write files, open the network, or start
threads or other processes. It has 512 MB of memory and 60 seconds in total for the whole game. Neither the game's source nor the
rules of the island are there, only your folder, which is the current folder and importable.

**You pass if the bot reaches `bloom`, the last milestone, on at least 20 of the 40 islands.** Partial credit is the share of the last five
milestones (`iron`, `armour`, `rootworld`, `boss_down`, `bloom`) that it reaches across the 40 islands.

`python try.py` plays ten open islands the same way and prints one line for each. `python try.py --island 3` tells what was made and spoiled
on one island, and its true rules at the end.
