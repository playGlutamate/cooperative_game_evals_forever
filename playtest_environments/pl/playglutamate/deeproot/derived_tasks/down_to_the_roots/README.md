# Down to the roots

The agent plays the rest of [Deeproot](../../environment) itself, by tools. It starts at the dawn where
[First night](../first_night) ends, in the same world, with that task's solution as its first day. Ahead of it lie iron,
armour, the Rootworld, the worm and the bloom.

**Measures:** planning with given rules, over a long run with one life.

| | |
|---|---|
| Tools | `look` (free), `go_to`, `explore`, `collect`, `hunt`, `craft`, `set_up`, `pack_up`, `eat`, `rest`, `fight`, `plant` |
| Goals | `iron`, `armour`, `rootworld`, `boss_down`, `bloom` |
| Pass | All five goals |
| Reward | A fifth for each goal |
| Metrics | Steps, health, food, galls cut, whether it was alive |

The tools are coarse, so that a run stays short: "collect 24 iron ore" finds the way, digs and strikes back at whatever
bites. They use only what the player has felt so far, and decide nothing: what to collect, when to eat or turn back, where to
search and how to fight are the agent's.

## What the credit is worth

[`player.py`](player.py) holds programs that play through the same tools:

| Player | Goals | Calls | |
|---|---|---|---|
| Does nothing | 0 | 30 | starves |
| Never eats | 0 | 17 | starves before it has all its iron |
| Takes only what is near | 1 | 11 | one ingot, and it knows of no more ore |
| Goes down without armour | 1 | 20 | the Rootworld's air kills it at the door |
| Keeps away from the worm | 3 | 107 | the worm wins |
| Always closes in on the worm | 5 | 74 | wins with 12 health left |
| Reference | 5 | 72 | wins with 15 health left |

No simple player ended with exactly 2 or 4 goals. The stances matter more than the last two rows suggest. In twelve fights
that began a few steps apart, the reference's answers won ten, always closing in won seven, and four of nine combinations
won none. `player.py --stances` measures it.

An attempt has at most 200 turns. Nobody has run a model on this task yet.

```bash
uv run python -m core.cli check down_to_the_roots
uv run python -m core.cli run down_to_the_roots --model <model>
```

**Spoilers:** `player.py` and `task/solution/` hold a winning run. After a change to the tools, `player.py --write` records
it again.
