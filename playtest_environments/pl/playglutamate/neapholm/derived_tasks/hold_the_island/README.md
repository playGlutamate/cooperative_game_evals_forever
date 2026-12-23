# Hold the island

An agent plays one whole game of [Neapholm](../../environment) in plain text: 24 days of farming, building and raising
dykes against tides that it knows from the start. It needs 25 people on the last morning, and there is no undo.

**Measures:** planning with given rules, over a long game. Nothing is hidden and nothing is random. The difficulty is
that the work for the highest tides has to start while the sea is still low, when food and beds seem more urgent.

| | |
|---|---|
| Tools | `rules`, `look`, `forecast(tide)` (all free) and `work(orders)`, 1 to 20 orders at a time |
| Pass | The verifier plays the orders again from the start and counts 25 people or more after night 24 |
| Reward | 1 for a pass. Otherwise up to 0.1 for the nights lasted, and up to 0.8 for people above the first three |
| Metrics | People at the end and at most, nights, ships, crafts, lighthouse stages, dykes, orders |

## How hard is it?

On the task's island, seed 6, from [`measure.py`](../../baselines/measure.py):

| Player | Won | People at the end, on average | At most |
|---|---|---|---|
| Any possible job, at random | 0 of 200 | 0.0 | 0 |
| [`keeper`](../../baselines/keeper.py), which knows the rules and builds rings of dykes, with random settings | 56 of 600 | 7.1 | 51 |

The reference solution is the best game of eight searches of 150 tries each by the keeper's `search`, with 47 people. We do not know the most
that is possible. No model has run this task yet.

The agent's last message is a note to the game's author. It is feedback, not part of the grade.

```bash
uv run python -m core.cli check hold_the_island
uv run python -m core.cli run hold_the_island --model claude-opus-5-6
```
