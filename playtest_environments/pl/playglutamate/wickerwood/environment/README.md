# Wickerwood

You are a walker woven from willow. Cross a wood of twenty floors, gather cards on the way, and beat the Feller, who has come
to cut it down.

An original deck-building roguelike, inspired by the kind of game that Slay the Spire made popular. The rules, cards, foes,
charms and names are our own. It is played entirely in text: every decision is one number from a list.

```bash
uv run python -m core.cli play wickerwood                 # play it in the terminal
uv run python -m core.cli play wickerwood --moves 1,1,1   # make these picks and print the game
uv run python playtest_environments/pl/playglutamate/wickerwood/environment/play.py --seed 7
```

## What makes it its own game

**The season wheel.** Every turn of a fight has a season, and the next turn has the next one. Most cards belong to a season
and *bloom* when they are played in it, which adds a second effect. So a good card now is often a better card in two turns.
Turn the Leaf moves the wheel by itself.

From turn 10 night falls and foes get stronger every turn, so nobody can win by waiting.

The full rules are printed when you start, from `RULES` in `wickerwood/text.py`. The numbers are all in `wickerwood/cards.py`.

## What a player can see

`describe()` is everything a player may know. It shows the whole map, what each foe will do next and after that, and which
cards are still to be drawn, but not their order. `state()` also holds the order and the seed, so **never show it to an agent**.
The tests swap the hidden cards and the luck to come in hundreds of positions, and the words must stay the same.

## From Python

The one action is `pick`, with the `number` of an option, counted from 1:

```python
from interfaces import Action
from wickerwood.env import Wickerwood

game = Wickerwood()
game.reset(seed=7)
print(game.describe())
game.step(Action("pick", args={"number": 1}))
```

Its tasks are in [`derived_tasks/`](../derived_tasks). How well simple players do is in [`baselines/`](../baselines). There is no art yet: recorded
runs are shown as text. Code is Apache-2.0.
