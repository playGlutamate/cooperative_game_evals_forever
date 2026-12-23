# outwit_the_keeper

Capability: `open_ended_level_design`, with `exact_planning`. The agent designs an island for Neapholm that **our best
player loses**, and hands in the plan that saves it. The plan is the proof that the island can be held.

![The same island twice: the designer's plan on the left, the keeper on the right](../../../../../../docs/media/outwit_the_keeper.webp)

*The island to beat. Our plan ends with 48 people. The keeper lights the lamp and builds a small ring, runs out of dry
fields, and ends with nobody, in each of its 8 searches. A search program found this, not a model.*

The verifier plays the plan with the game's own rules. Then the keeper, a program that plays 808 games in its head and
keeps the best, tries the same island. Both numbers of people count: to pass, the plan needs 25 or more, the keeper has to
stay below 25, and the plan has to be at least 20 ahead. The agent has the keeper's source, so it can read what the
keeper does not see. `replay.json` shows the plan being carried out.

- **An island must be one that the game could make.** Land, heights, woods, rocks, tides and gales are held to what
  the first 20,000 islands of `make_island` show. Only the arrangement is free.
- **Luck does not help.** The keeper's searches use other random numbers in the verifier than in the agent's copy.
- **A keeper that breaks down has not lost.** Such an island is refused.

Why 20 people? On ordinary islands, luck gets you less. The keeper wins 38 of the 48 islands with the seeds 3000 to 3047.
On the 400 from seed 3000 on, a fast copy of it that we wrote in C++ loses 59. A search for plans saves 13 of
these, and at most by 14 people more than the keeper.

"Can be held" is all that the plan proves. It does not say that an island is fair to a person who meets it for the first
time. The keeper is a good player and not a perfect one: it was written for ordinary islands.

## Beat the record

People and programs are both welcome, and so is your coding agent. From the repository's root:

```bash
uv run python -m core.cli record outwit_the_keeper    # shows the board and writes a first try
```

It says what to do next, up to the link that sends your file. [Beat a record](../../../../../../docs/records.md) has the four steps on one page, and a
prompt for your agent.

**You can play every island on the board**, in the browser, and try to save it yourself:

```bash
uv run python <this folder>/play_island.py <this folder>/records/48_search.json
```

With a file name such as `duel.local.webp` behind it, the same program films the plan next to the keeper's, as above.

The [entries](records) are public, so a model that has seen this repository could hand one in. Compare a submitted
file with them before you trust a pass.
