# Fix the bot

An agent gets our trained [reference bot](../../reference_bot) for [Deeproot](../../environment) after somebody
damaged its code in five places. It no longer wins at all. There is no test, no log and no older version: the agent
has to watch it play, find out what goes wrong, and repair it.

**Measures:** long-horizon debugging. The five faults lie in layers. One stops every game at the armour, some show
only near the edge of the world or in the fight with the worm, and one shows only after everything else has gone
right.

| | |
|---|---|
| Tools | `bash` in a container with the game's source, the damaged bot and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The bot reaches `bloom` in at least 16 of 20 hidden worlds |
| Reward | The share of the 20 worlds that it wins |
| Metrics | Wins, median steps of the wins, and every game's milestones, steps and problems |

Rewriting the bot is allowed. [Build the bot](../build_the_bot) starts from nothing and asks for 10 wins; this one
starts from a good design and asks for 16, so a single fault left in is enough to fail.

The grader is the one of Build the bot, with its own worlds: see there for how submitted code is kept apart, for the
weak spot, and for how to make a film of the best game.

No answer can end the grading without a verdict: whatever is not a plain, small action becomes `wait`. [`graders/`](../../graders)
has the rule, a list of hostile answers and bots, and a script that sends them through this grader.

**Spoilers:** `bugs.py` lists the faults, and `task/solution/` holds the undamaged bot. Neither is in reach of the
agent. After a change to the reference bot, copy it to both solutions and run `bugs.py`.

```bash
uv run python -m core.cli check fix_the_bot
uv run python -m core.cli run fix_the_bot --model claude-opus-5-6
```
