# A walker that learns the wood from nothing

```bash
uv run python -m core.cli train wickerwood
```

This needs no Docker, key or account. In two to three minutes on four cores a walker that knows only the rules learns to
beat the Feller in about 79 of 100 woods, and a page shows how it does. Try `--seed 1` for another one, or `--rounds 34` to go
on after the 24 usual rounds.

![A training, round by round: threads climb a dark wood and end higher every time, while cards change places on their shelf](../../../../../docs/media/wickerwood_training.webp)

## What is learned, and what is written by hand

| By hand | Learned |
|---|---|
| The rules of the game, so that it can play one turn out in its head before it picks | What the end of such a turn is worth |
| What it looks at: 22 things in a fight, 82 between fights, and 12 about the next place | How much each of them counts. All start at 0 |
| That it learns from how far a walk got, with 10 floors more for the Feller's fall | Which cards and charms to take, buy, graft or throw out |
| How much it tries out | Which way to go, and when to rest |

Nobody tells it that a hit is better than none, that dying is bad or that a card is strong. So its first walks are dice.

After each round of 600 walks, `wood_learner.py` asks one question of all it has seen: how far did the walks get that looked like
this? The answer is a sum with one weight for each thing it looks at, fitted by least squares. A fight is judged by what it
changed: what the walk was worth after it, less what it was worth before.

It plays with the weights a little off, most for what it is unsure of. And in 40 of 100 walks it loves one card for no
reason. Without that, one training decided early that Long Day is a bad card, hardly took it again and so never found out
that it is a good one.

## How good it gets

After training it walks through 1,000 woods that no training here used, without trying things out:

| Walker | Beat the Feller, of 1,000 | Trained for |
|---|---|---|
| This one, seed 0 | 811 | 2 min 24 s, with two pages open |
| This one, seed 1 | 783 | 2 min 1 s |
| This one, seed 2 | 770 | 2 min 1 s |
| This one, seed 5, on another machine | 812 | 2 min 17 s |
| [The bot that we ship](../derived_tasks/build_the_walker) | 820 | 27 minutes |
| The same bot with the numbers that a person gave it, before its training | 279 | |

These are the only four trainings with these settings and test woods. The settings were chosen on other woods. The shipped bot
thinks each turn through in six futures and ours in one, but that is not what makes the difference: on 200 other
woods it won 171 either way.

The walks of the rounds win less often than the test, because the walker tries things out in them.

## What the page shows

- **The climb.** Every walk of the round is a thread, and a light shows where it ended. Pick a light to watch that walk: it is
  walked again, pick by pick, with the weights of that time.
- **What it takes.** For each card, how often it was taken when it was offered. The cards change places after every round.
- **The last walk** of the round, with its cards and charms. It is always the last one, however it went.
- **What it can beat.** For each foe, how many of the round's fights with it were won.

The first rounds take a second or two, too short to see. The page shows each for four and a half seconds, so it is a little
behind at first.

## The folder

`runs/wickerwood-training` holds `rounds.jsonl` (the plan, every walk, a line after each round, and the test), `minds/` (the
weights after each round) and `state.json` (what it needs to go on). A round that is cut off is walked again. A seed gives the
same walker whether or not it was stopped on the way.

**Spoiler:** a walker trained like this wins more often than [Build the walker](../derived_tasks/build_the_walker) asks for. No agent's container
contains this folder.
