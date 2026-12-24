# Safe till dawn

The lowest step of [the ladder](../../../../../../docs/models.md#the-ladder). A bot of twenty lines hides from the monsters of
[Deeproot](../../environment) and dies all the same. One insight and one changed number save it.

It leads to [Night bot](../night_bot), where the bot must also find wood, make its tools and reach stone before dark.

**Measures:** finding a mistake from a story of what happened. `try.py` tells a night step by step, and where the monster stood each
time that it struck.

| | |
|---|---|
| Tools | `bash` in a container with the bot, the game's source and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | Alive at sunrise in at least 20 of 30 hidden worlds |
| Reward | The share of the 30 worlds in which the bot is alive at sunrise |
| Metrics | For every world: the last step, what killed the bot, and any problem |

## See it before and after

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/watch/page.py
```

No Docker, key or account. It plays the same night twice, with the bot as it was and with the repaired one, and opens a page
that shows both side by side and step for step, cut open so that one sees how deep the bots sit. `--bot <folder>` shows a repair of your own. The page of an attempt looks the same. **It gives the answer away.**

## Why 20 of 30

| Bot | 1,000 open worlds, seeds 6000 to 6999 | 30 hidden worlds | Passes |
|---|---|---|---|
| Stands still | 42 | 4 | no |
| [The bot that the agent gets](task/workspace/bot/bot.py) | 41 | 4 | no |
| **The solution** | **932** | **26** | yes |
| Other numbers that also work | 919 to 927 | 25 | yes |

The worlds that remain are bad luck with the ground, such as a cave under the bot. A first mark of 24 left too little room for that,
so we lowered it after seeing the last column.

**What we know about small models:** no model has posted an attempt. A small model that worked as a helper of the author did solve it
in our own trial, outside the containers and without the harness: 11 tool calls and 69 seconds, from 0 to 10 of its first ten worlds.
That is one trial, and it is no result to compare with.

## Sit in the agent's place

```bash
uv run python -m core.cli check safe_till_dawn
docker run --rm -it --network none cge/playglutamate/deeproot/safe_till_dawn:workspace bash
```

The first command builds the containers and tests the task. The second opens the agent's workspace, which is gone when you leave.
`python try.py` starts there.

## How it is graded safely

As [Build the bot](../build_the_bot#how-it-is-graded-safely) is: the game runs in the verifier, and the bot in its own process for each
night, as a throwaway user in a second root filesystem without the game or the seeds. The seeds are fixed and this repository is
public, so an agent with a network could prepare for them. The workspace has none.

```bash
uv run python -m core.cli run safe_till_dawn --model claude-haiku-5-5
```

**Spoiler:** `task/solution/` holds a bot that does it.
