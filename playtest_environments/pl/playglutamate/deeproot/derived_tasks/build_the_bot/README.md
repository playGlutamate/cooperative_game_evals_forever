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
| Pass | The bot reaches `bloom` in at least 10 of 20 hidden worlds |
| Reward | The share of all milestones reached across the 20 worlds |
| Metrics | Wins, median steps of the wins, and every game's milestones, steps and problems |

## How it is graded safely

The game runs in the verifier. The bot runs in its own process for each game, as a throwaway user in a second root
filesystem, and sees only observations. It cannot write files, start processes or threads, or use the network, and
the game's source and the seeds are not there. The seeds have 45 to 48 bits, so a bot that ships its own copy of the
world generator cannot find them by trying.

No answer can end the grading without a verdict: whatever is not a plain, small action becomes `wait`. [`graders/`](../../graders)
has the rule, a list of hostile answers and bots, and a script that sends them through this grader.

**Weak spot:** the seeds are fixed and this repository is public. An agent with access to the network could prepare
for these twenty worlds; the workspace has none.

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
