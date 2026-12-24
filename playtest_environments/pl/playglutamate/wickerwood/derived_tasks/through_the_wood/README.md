# Through the wood

An agent plays one whole run of [Wickerwood](../../environment) by picking numbers from a list in plain text. The rules are
given. What is hard is the length: a card taken on the second floor decides how the fight on the twentieth goes.

**Measures:** long-horizon strategy.

| | |
|---|---|
| Tools | `look` (free) and `pick(number)` |
| Pass | The Feller is beaten on floor 20 |
| Reward | Floors cleared, out of 20. A loss on the last floor is worth 0.95 |
| Verdict | One check for each milestone on the way, and the number of floors and picks |

Every attempt gets the same wood, seed 3006. This is how the [baselines](../../baselines) do in it, with other luck in their
own choices each time:

| Player | Won | Floors cleared, on average |
|---|---|---|
| `random` | 0 of 100 | 2.2 |
| Always the first option | 0 of 1 | 3 |
| `greedy` | 0 of 100 | 7.2 |
| `search` | 16 of 40 | 19.4 |

The solution is the shortest run that `search` won, in 193 picks. Its longest took 246. An agent never sees the order of its
cards or the seed, and a pick that is not on the list says only that. Nobody has run a model on this task yet.

```bash
uv run python -m core.cli check through_the_wood
uv run python -m core.cli run through_the_wood --model <model>
uv run python -m core.cli replay through_the_wood
```

The last command opens an attempt, once one has been posted: its walk beside a hundred of `greedy` in the same wood, and each of
them plays when you pick it.
