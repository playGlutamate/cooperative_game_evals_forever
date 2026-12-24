# Wickerwood

You are a walker woven from willow. Cross a wood of twenty floors, gather cards on the way, and beat the Feller, who has come
to cut it down.

An original deck-building roguelike, inspired by the kind of game that Slay the Spire made popular. The rules, cards, foes,
charms and names are our own. Every decision is one number from a list, so it
can be played entirely in text, as agents do, or on a page.

![A fight in summer: the walker, two foes, the season wheel, and a card that blooms](../../../../../docs/media/wickerwood.png)

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Then run this from its root:

```bash
uv run python -m core.cli play wickerwood                 # play it in the browser
uv run python -m core.cli play wickerwood --moves "1,1,1"   # make these picks and print the game
uv run python playtest_environments/pl/playglutamate/wickerwood/environment/play.py --seed 7   # in the terminal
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

## The page

`web/` holds the page and its small server, which listens on this machine only. Click a card and then a foe, or use the
keys: 1 to 9 pick a card and then a foe, E ends the turn. All pictures are drawn by code in `web/art.js`, without
libraries or image files, and are Apache-2.0 like the rest.

A recorded walk plays on the same page. `replay` opens the first one, and `web/walk_page.py` makes one HTML file of any
`wickerwood-walk/1` film:

```bash
uv run python -m core.cli replay wickerwood
```

`replay wickerwood --learn` puts one bot before and after training side by side, floor by floor in the same wood, with its
learning curve and its wins in 200 other woods. It shows two woods, fixed before anybody had seen them played: both lose on
seed 4242, and both win on seed 4243. `web/learn_page.py` makes the page.

`uv run python -m core.cli train wickerwood` trains a walker from nothing in two to three minutes, and `web/watch_training.py`
shows every walk and every card while it does. [`reference_bot/`](../reference_bot) says how.

The page gets `view()` from `web/view.py`, which names every field it lets through. The seed and the order of the cards
never leave the server; the seed is printed in the terminal. A test swaps the hidden cards in hundreds of positions, and
the view must stay the same to the byte.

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

Its tasks are in [`derived_tasks/`](../derived_tasks). How well simple players do is in [`baselines/`](../baselines). Recorded
runs open on the page, with `core.cli replay`. Code is Apache-2.0.
