# The night bot

The first rung of bot building. An agent gets a short bot for [Deeproot](../../environment) that works: it cuts wood, makes a
workbench and a wooden pick, and then stands still until the husks come at dusk. The agent repairs it until it lives through its
first night in worlds that it has never seen.

It stands between [First night](../first_night), where the agent plays by itself with tools, and
[Build the bot](../build_the_bot), where a bot has to win the whole game and nothing says how well it does.

**Measures:** improving by testing. `try.py` plays the bot in as many worlds as the agent likes. For one world it tells what the
bot did, why the game refused it and what killed it, and draws how it ended. The agent has to use that, and to notice that ten
good worlds do not mean forty.

| | |
|---|---|
| Tools | `bash` in a container with the game's source and Python 3.12, and `view_image` |
| Collected | The folder `bot/` |
| Pass | All four goals (a log, a workbench, a stone pick, alive at dawn) in at least 37 of 40 hidden worlds |
| Reward | The share of stone picks and of dawns. The example bot makes the log and the workbench already, so they do not count |
| Metrics | For every world: the goals, the last step, what killed the bot, and any problem |

## Why 37 of 40

Each bot played the same 1,000 open worlds, seeds 6000 to 6999. The last column is worked out from "all four".

| Bot | Log | Workbench | Stone pick | Dawn | All four | Reward | Would pass |
|---|---|---|---|---|---|---|---|
| Does nothing | 0 | 0 | 0 | 52 | 0 | 0.03 | never |
| [The example](task/workspace/bot/bot.py) that the agent gets | 981 | 935 | 0 | 48 | 0 | 0.02 | never |
| [A quick first try](baselines/first_try.py): dig down and wait | 981 | 935 | 0 | 861 | 0 | 0.43 | never |
| [The same with one repair](baselines/second_try.py): take the workbench along | 981 | 935 | 831 | 879 | 801 | 0.86 | 3 times in 100 |
| **The solution** | 1000 | 999 | 994 | 998 | **994** | 1.00 | always |

An agent wrote all of them, the first try in one go and before it had looked at any failed world. Only the example's way of walking was corrected in all of them later. It knew the engine and had read
the graders of the other bot tasks, so a newcomer's first try may do worse. No model has attempted the task yet.

In the 40 hidden worlds they reached all four goals in 0, 0, 0, 33 and 40.

What separates the last two is what the failed worlds teach: a trunk with no open side cannot be mined, nothing cuts the living
root, some holes end in a cave, and a husk strikes through two blocks of earth.

The solution was finished on seeds 5000 to 5199, and corrected once more after a look at five failed worlds from the 1,000 above.
So its row is slightly kind to it. It played the hidden worlds only after that.

## Sit in the agent's place

```bash
uv run python -m core.cli check night_bot
docker run --rm -it --network none cge/playglutamate/deeproot/night_bot:workspace bash
```

The first command builds the containers and tests the task. The second opens the agent's workspace, which is gone when you leave.
`python try.py` starts there.

## How it is graded safely

As [Build the bot](../build_the_bot#how-it-is-graded-safely) is: the game runs in the verifier, and the bot in its own process
for each world, as a throwaway user in a second root filesystem without the game, the seeds or the verdict. The hidden seeds are
fixed and this repository is public, so an agent with a network could prepare for them. The workspace has none.

```bash
uv run python -m core.cli run night_bot --model claude-haiku-5-5
```

**Spoiler:** `task/solution/` and `baselines/` hold bots that do it.
