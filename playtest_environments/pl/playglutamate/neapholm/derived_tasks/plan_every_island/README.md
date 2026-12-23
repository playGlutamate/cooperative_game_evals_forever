# Plan every island

An agent writes a program that plays [Neapholm](../../environment). The program sees an island once, with all its tides,
and has 10 seconds to print a plan for the whole 24 days. It is judged on 12 islands that the agent has never seen.

**Measures:** building a planner, and measuring it without help. The rules and the island maker are given, and nothing is
hidden or random. So the agent has to decide how to search a very large space of plans in little time.

It differs from its neighbours: in [`hold_the_island`](../hold_the_island) the agent plays one island itself. The bots of
Deeproot's [`build_the_bot`](../../../deeproot/derived_tasks/build_the_bot) and Wickerwood's
[`build_the_walker`](../../../wickerwood/derived_tasks/build_the_walker) react turn by turn to a game that keeps secrets.

| | |
|---|---|
| Tools | `bash` in a container with the game's rules and Python 3.12 |
| Collected | The folder `planner/` |
| Pass | 10 people or more on the last morning, on average over the 12 hidden islands, and one island with 12, which wins its game |
| Reward | That average, out of 20 |
| Verdict | People, nights, ships and skipped orders for each island, and the best game as a replay |

The program runs as a user without rights in a jail that holds neither the game nor the seeds. The last plan it printed
counts, also when its time runs out, and the grader plays it on its own copy of the game.

## How hard is it?

On islands 1000 to 1047, which are not the hidden ones, from
[`measure.py --planners`](../../baselines/measure.py):

| Planner | People, on average | Worst and best island |
|---|---|---|
| Any possible job, at random | 0.8 | |
| The [keeper](../../baselines/keeper.py), which builds rings of dykes, with random settings | 1.4 | 0 and 5 |
| The best of 0.5 seconds of such games | 6.7 | 0 and 13 |
| The best of 2 seconds | 9.6 | 3 and 15 |
| The best of 7 seconds | 12.0 | 6 and 19 |

The reference solution is the last of these. On the hidden islands it kept 11.8 on average. We do not know the most that is
possible. Search times depend on the computer, so your numbers will differ a little. No model has run this task yet.

```bash
uv run python -m core.cli check plan_every_island
```
