# The halfway bot

The first rung of bot building in [Wickerwood](../../environment). An agent gets a short bot that plays its dearest card first,
without looking at what the foes are about to do. It improves the bot until it crosses half the wood, in woods that it has never
seen.

It stands between [Your first bot](../../../../../../docs/first-bot.md), a page that says what to change, and
[Build the walker](../build_the_walker), where a bot has to win the whole wood and nothing says how well it does. Its sibling
is Deeproot's [Night bot](../../../deeproot/derived_tasks/night_bot).

**Measures:** improving by testing, in a game of chance. `try.py` counts how far the bot gets in 100 woods or more, and tells a
lost fight turn by turn: what the foe was about to do, what the bot played, what it kept in its hand and what that cost. The
agent has to find the reason in that, and to tell a better bot from a lucky one.

| | |
|---|---|
| Tools | `bash` in a container with the game's rules and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | Floor 10 cleared in at least 80 of 100 hidden woods |
| Reward | How often floors 8, 9 and 10 are cleared, a third each |
| Metrics | How many walks ended on each floor, and every walk's floors, picks and problems |

## Why 80 of 100

Each bot walked through the same 1,000 open woods, seeds 6000 to 6999, and then through the hidden ones. The last column is
worked out from the 1,000.

| Bot | Floor 7 | Floor 10 | Reward | Hidden woods, floor 10 | Would pass |
|---|---|---|---|---|---|
| Ends every turn at once | 0 | 0 | 0.00 | 0 of 100 | never |
| [The example](task/workspace/bot/bot.py) that the agent gets | 389 | 99 | 0.16 | 9 of 100 | never |
| [A quick first try](baselines/first_try.py): hit, and guard against what is coming | 723 | 353 | 0.46 | 39 of 100 | never |
| [The same with one repair](baselines/second_try.py): go around hard fights, rest when hurt | 901 | 687 | 0.76 | 67 of 100 | once in 100 |
| **The solution** | 990 | **957** | 0.97 | **96 of 100** | always |

A bot that gets there 85 times in 100 passes 93 times in 100. An agent wrote all of these, each in one go: it had seen how far
other bots get and in what kind of place they are lost, but read no lost fight. It knew the engine well, so a newcomer's first try
may do worse. No model has attempted the task yet.

The solution does not look ahead. It weighs each card by what it does now, counts a foe that falls as blows that never come,
looks for the kindest way on the map, and leaves weak cards where they are. It wins about 12 whole woods in 100.

## Sit in the agent's place

```bash
uv run python -m core.cli check halfway_bot
docker run --rm -it --network none cge/playglutamate/wickerwood/halfway_bot:workspace bash
```

The first command builds the containers and tests the task. The second opens the agent's workspace, which is gone when you leave.
`python try.py` starts there.

## How it is graded safely

As [Build the walker](../build_the_walker#how-it-is-graded-safely) is, with the same jail, and the same view of the game without
the seed or the order of the cards. The hidden seeds have 63 bits. They are fixed and this repository is public, so an agent
with a network could prepare for them. The workspace has none.

```bash
uv run python -m core.cli run halfway_bot --model claude-haiku-5-5
uv run python -m core.cli replay halfway_bot
```

The second command opens the attempt: all hundred walks of the bot that was handed in beside those of the bot that it was given,
each as a light where it ended. The best walk plays when you pick it.

**Spoiler:** `task/solution/` and `baselines/` hold bots that do it.
