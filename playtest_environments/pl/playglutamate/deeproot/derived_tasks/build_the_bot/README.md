# Build the bot

An agent gets the source and the rules of [Deeproot](../../environment), a whole block-survival game, and an empty
bot. It has to write one that wins on worlds it has never seen: gather, craft, live through the nights, find iron,
dig to the Rootworld, beat a giant worm and carry the heartseed home.

**Measures:** long-horizon bot building. A win takes well over a thousand actions, and nothing in the workspace
says how well a bot plays. The agent has to decide what to measure, build it, and use it to find out why games are
lost.

| | |
|---|---|
| Tools | `bash` in a container with the game's source and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The bot reaches `bloom` in at least 30 of 40 hidden worlds |
| Reward | The share of all milestones reached across the 40 worlds |
| Metrics | Wins, median steps of the wins, and every game's milestones, steps and problems |

## Why 30 of 40

A first bot written by hand, without any training, already wins 5 or 6 of 10 games. Each bot here played the same 200 open
worlds (seeds 3000 to 3199). The last column is worked out from its wins:

| Bot | Wins | Would pass |
|---|---|---|
| Our first bot, everything by hand | 105 of 200 | 3 times in 1,000 |
| Our later bot, untrained, with the fight by hand | 111 of 200 | 9 times in 1,000 |
| [A first try by another author](../../reference_bot/baselines/first_try.py), from the rules and the engine | 118 of 200 | 3 times in 100 |
| **Our later bot, trained** | **188 of 200** | **always** |

A bot that wins 70% of its games passes about 3 times in 10, and one that wins 85% passes 97 times in 100. An earlier version
asked for 10 of 20 worlds, and that first try passed it. Its author, an agent, had read this page and the grader, but not our
bot.

## How it is graded safely

The game runs in the verifier. The bot runs in its own process for each game, as a throwaway user in a second root
filesystem, and sees only observations. It cannot write files, start processes or threads, or use the network, and
the game's source and the seeds are not there. The seeds have 45 to 48 bits, too many for a bot to
try one by one.

No answer can end the grading without a verdict: whatever is not a plain, small action becomes `wait`. [`graders/`](../../graders)
has the rule, a list of hostile answers and bots, and a script that sends them through this grader.

**Weak spots:**

- The seeds are fixed and this repository is public. An agent with access to the network could prepare for these forty
  worlds; the workspace has none.
- The random numbers behind a world come from a simple 48-bit generator, so the search for a seed can be cut short. Given
  the exact numbers behind one vein of ore, a search in C left about 122,000 seeds after 8.5 minutes. A bot has 60 seconds
  of Python for the whole game, and would first have to work those numbers out from what it sees. We have not seen it done.

## Watch the best game

The replay has about 60 states of the best game, and all of its actions. This turns them into a film:

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/environment/play.py replay <rollout>/replay.json --film film.json
```

**Spoiler:** `task/solution/` holds our trained [reference bot](../../reference_bot).

```bash
uv run python -m core.cli check build_the_bot
uv run python -m core.cli run build_the_bot --model claude-opus-5-6
```
