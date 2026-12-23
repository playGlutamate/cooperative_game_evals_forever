# outwit_the_keeper

Capability: `open_ended_level_design`, with `exact_planning`. The agent designs an island for Neapholm that **our best
player loses**, and hands in the plan that saves it. The plan is the proof that the island can be held.

![The same island twice: the designer's plan on the left, the keeper on the right](../../../../../../docs/media/outwit_the_keeper.webp)

*The island to beat is an atoll, with the hall in its lagoon. Our plan builds dykes around the south, farms the floor of the
lagoon and ends with 33 people. The keeper ends with nobody. A search program found this, not a model. We also looked for
another plan from nothing, 175 times: none held the island.*

The verifier plays the plan with the game's own rules. Then the keeper, a program that plays 808 games in its head and
keeps the best, tries the same island. Both numbers of people count: to pass, the plan needs 25 or more, the keeper has to
stay below 25, and the plan has to be at least 20 ahead. The agent has the keeper's source, so it can read what the
keeper does not see. `replay.json` shows the plan being carried out.

- **An island stays within the game's limits.** Land, heights, woods, rocks, tides and gales are held to what
  the first 20,000 islands of `make_island` show. The arrangement is free, so there can be cliffs that the game, which
  smooths its land, would not make.
- **The keeper has luck of its own.** The verifier always uses the same random numbers, so a file always gets the same score.
  They are not the ones the agent's copy starts with. With other numbers the keeper ends elsewhere: on the island above it
  never won in 200 sets of 8 searches, but in 31 of them it came closer than 20 people.
- **A keeper that breaks down has not lost.** Such an island is refused.

Why 20 people? On ordinary islands, luck gets you less. Of 600 of them the keeper loses 52. A search for plans saves 11 of
these, and at most by 18 people more than the keeper.

"Can be held" is all that the plan proves. It does not say that an island is fair to a person who meets it for the first
time. The keeper is a good player and not a perfect one: it was written for ordinary islands.

## The keeper

It grew out of [`baselines/keeper.py`](../../baselines/keeper.py), which had two blind spots that made the design too easy: it only
settled around the hall, and it only built houses inside its ring. One sort was enough to beat it: put the
water next to the hall. This one also settles around other hills. How many islands it
loses without and with that, in 8 searches of 101 games:

| The tiles of ordinary islands, moved so that around the hall lies | Only at the hall | This keeper |
|---|---|---|
| nothing moved (200 islands) | 11% | 9% |
| anything | 16% | 20% |
| the water | 52% | 32% |
| the lowest land | 72% | 63% |
| the highest land | 10% | 8% |
| the woods | 21% | 22% |
| the grass | 8% | 10% |

The other rows are 80 islands each, so a few percent mean nothing. An island that the keeper loses is not yet a pass, because
somebody has to hold it: with the water or the lowest land at the hall, a search for plans got 20 people ahead on 2
of 80 islands each. These numbers, and the 600 islands above, come from a fast copy of the keeper that we wrote in C++. Its
rules gave the same result as the game's in 300 of 300 games.

## Beat the record

People and programs are both welcome, and so is your coding agent. From the repository's root:

```bash
uv run python -m core.cli record outwit_the_keeper    # shows the board and writes a first try
```

It says what to do next, up to the link that sends your file. [Beat a record](../../../../../../docs/records.md) has the four steps on one page, and a
prompt for your agent.

**You can play every island on the board**, in the browser, and try to save it yourself:

```bash
uv run python <this folder>/play_island.py <this folder>/records/33_search.json
```

With a file name such as `duel.local.webp` behind it, the same program films the plan next to the keeper's, as above.

The [entries](records) are public, so a model that has seen this repository could hand one in. Compare a submitted
file with them before you trust a pass.
