# Train the bot yourself

```bash
uv run python -m core.cli train deeproot
```

This trains the bot on your machine, from the start. No Docker, key, account or network. Stop with Ctrl+C whenever you
like: the same command goes on after the last finished round.

**What is learned:** how to move in the fight with the worm, 24 numbers, all 0 at first. **What is not:** the plan of the
bot, which is written by hand. After round 8, training also changes the 14 numbers of that plan.

## What to expect

Eight rounds and the test took between 3 and 4½ minutes on four cores. We did it with four random seeds:

| `--seed` | Wins on the 200 test worlds |
|---|---|
| 0 | 169 |
| 1 | 171 |
| 2 | 169 |
| 3 | 184 |
| Before any training | 50 |
| With a fight written by hand | 111 |
| The bot that we ship, trained for longer (`train.py`) | 188 |

Most of it comes in the first four rounds. After each round the bot plays 24 worlds that it does not train on. That is few, so
the count goes up and down by several worlds from one round to the next, also when nothing has changed much. The test at the
end is the number to quote.

The same `--seed` gives the same training on any number of cores. `--rounds 12` goes on after round 8: with seed 0
that brought 178 wins instead of 169 and took ten minutes in all. It is one run, and chance alone can do as much. `--new`
starts again and keeps the old folder beside the new one.

## The folder

`runs/deeproot-training/` holds it all:

| File | What it is |
|---|---|
| `rounds.jsonl` | One line for each event. A program that shows the training needs only this and the films |
| `films/003.json` | The game that the bot played after round 3, as `deeproot-film/1` |
| `numbers.json` | The numbers of the bot as it is now. `run.py --checkpoint` plays with them |
| `state.json` | What the next start needs to go on |

## `rounds.jsonl`

Each line is one JSON object, and its `kind` says what it is. Lines are added as things happen. A line without a line break at
its end is still being written.

When a stopped training goes on, the file is replaced by one without the lines of the round that was cut off, and that round is
played again. So all lines that you see are valid. If the file gets shorter or its first line changes, read it from the start.

**`start`**, the first line:

| Field | |
|---|---|
| `schema` | `deeproot-training/1` |
| `settings` | `crowd`: members of a population. `keep`: how many the next round is built on. `fights`, `games`: worlds for each member. `checks`, `tests`: worlds for looking and for the test |
| `milestones` | The names of the nine milestones, in order |
| `fight_rounds` | After this round, members play whole games |
| `rounds` | How many are planned. It changes when somebody trains further |
| `check_seeds`, `test_seeds` | The first and the last world of each kind |
| `film_seed`, `cores` | The world of the films, and the processors of this machine |

**`member`**, as soon as one member of a population has played all worlds of the round:

| Field | |
|---|---|
| `round`, `stage` | `stage` is `fight` or `whole game` |
| `member` | Its number. Number 0 is the bot as the round began |
| `games`, `wins` | In a round of fights, members start where the worm wakes, and a win is a beaten worm. In a round of whole games it is the bloom |
| `score` | What training goes by. Do not compare scores between the two stages, which count differently |
| `damage` | The share of the worm's health that it took away, on average |
| `reached` | Only for whole games: in how many of them it reached each of the nine milestones |

**`round`**, one for each round. Round 0 is the bot before training:

| Field | |
|---|---|
| `round`, `stage` | `stage` is `untrained`, `fight` or `whole game` |
| `seconds` | Time spent on training so far, without the pauses |
| `seeds` | The worlds that the members played |
| `kept`, `best_member` | The numbers of the members that the next round is built on, the best first, and the first of them |
| `best`, `mean` | Of the scores |
| `numbers` | The bot after the round, by name |
| `spread` | How widely the next round will search around each number |
| `check` | The bot after the round, on worlds that training never uses: `seeds` (first and last), `games`, `wins`, `mean_milestones`, and `reached`, the number of worlds for each milestone |
| `film` | The bot after the round in world 4242, which was chosen before anybody had seen it played: `file`, `of`, `seed`, `won`, `milestones`, `steps`. `of` is `centre`: the same bot as in `check`, not the best member, whose score is flattered by luck |

**`stop`**, the last line after Ctrl+C. It has no other fields.

**`test`**, at the end:

| Field | |
|---|---|
| `round` | The round whose numbers were tested. It is always the last one, never the best-looking one |
| `seeds`, `games`, `wins`, `mean_milestones` | On worlds that neither training nor the checks use |
| `low`, `high` | Where the share of wins would lie over many more worlds, right 95 times in 100. Two decimals |
| `others` | Wins of three other bots on the same worlds: `untrained`, `by_hand`, `shipped`. Empty if they were not measured on these |
| `times_tested` | Above 1, somebody has trained on after seeing a test. Whoever picks the best of several tests flatters the bot |
