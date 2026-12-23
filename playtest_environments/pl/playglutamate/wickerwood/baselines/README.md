# How much do choices matter?

Players of rising skill on the same 200 woods, seeds 1001 to 1200. The game and the players were tuned on seeds 1 to 100 only.

| Player | Won | Floors cleared of 20, on average | What it does |
|---|---|---|---|
| `random` | 0 of 200 | 2.8 | Any option |
| `greedy` | 0 of 200 | 8.0 | The biggest effect for its sap, now. The first card offered. Never plans for blows or seasons |
| `only_fights` | 7 of 200 | 11.5 | Fights like `search`, chooses at random between fights |
| `only_between` | 9 of 200 | 11.4 | Fights like `greedy`, chooses like `search` between fights |
| `search` | 66 of 200 | 16.6 | Plays each turn out in 6 imagined futures, and picks its path and cards by a table of taste |

- The players see only what a person would. `search` shuffles the unknown cards anew before it looks ahead.
- Fighting well and building well are each worth about the same, and neither is enough alone.
- `search` is not the limit of the game. Its judgement of cards was written by hand and never trained. A bot like it, with
  trained numbers, wins 170 of the same 200 woods: see [Build the walker](../derived_tasks/build_the_walker). Looking at four times
  as many futures did not help it: 31 wins against 34 on seeds 1 to 100.
- `greedy` chooses its path at random. With other luck in those choices it won 1 of the same 200 woods, so it can win, but
  hardly ever does.
- `search` makes 148 picks in the middle run and 166 in the middle win. Moves with only one option count too.

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/baselines/measure.py --seeds 1001-1200 \
    --players random greedy only_fights only_between search
```

These are programs, not models. No model has played this game yet.
