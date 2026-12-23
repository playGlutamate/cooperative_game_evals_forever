# Train the bot yourself

```bash
uv run python -m core.cli train deeproot
```

This trains the bot on your machine, from the start. No Docker, key, account or network. Stop with Ctrl+C whenever you
like: the same command goes on after the last finished round.

**What is learned:** how to move in the fight with the worm, 24 numbers, all 0 at first. **What is not:** the plan of the
bot, which is written by hand. After round 8, training also changes the 14 numbers of that plan.

## The folder

`runs/deeproot-training/` holds it all:

| File | What it is |
|---|---|
| `rounds.jsonl` | One line for each event. A program that shows the training needs only this and the films |
| `films/003.json` | The game that the bot played after round 3, as `deeproot-film/1` |
| `numbers.json` | The numbers of the bot as it is now. `run.py --checkpoint` plays with them |
| `state.json` | What the next start needs to go on |

## `rounds.jsonl`

Lines are only added. Each is one JSON object, and its `kind` says what it is. A line without a line break at its end is
still being written. When a stopped training goes on, a round that was cut off is played again, and the file is replaced by one
with the same finished lines. `--new` starts a new file.

**`start`**, the first line:

| Field | |
|---|---|
| `schema` | `deeproot-training/1` |
| `settings` | `crowd`: members of a population. `keep`: how many the next round is built on. `fights`, `games`: worlds for each member. `checks`, `tests`: worlds for looking and for the test |
| `milestones` | The names of the nine milestones, in order |
| `fight_rounds` | After this round, members play whole games |

**`round`**, one for each round. Round 0 is the bot before training, and has no members:

| Field | |
|---|---|
| `round`, `stage` | `stage` is `untrained`, `fight` or `whole game` |
| `seconds` | Time spent on training so far, without the pauses |
| `seeds` | The worlds that the members played |
| `members` | One for each: `score`, `wins` in those worlds, and `milestones` on average. The first is the bot as the round began |
| `best`, `mean` | Of the scores. Do not compare them between the two stages, which count differently |
| `numbers` | The bot after the round, by name |
| `spread` | How widely the next round will search around each number |
| `check` | The bot after the round, on worlds that training never uses: `seeds` (first and last), `games`, `wins`, `mean_milestones`, and `reached`, the number of worlds for each milestone |
| `film` | The bot after the round in world 4242, which was chosen before anybody had seen it played: `file`, `seed`, `won`, `milestones`, `steps` |

In a round of fights, members start where the worm wakes. So they all have at least seven milestones, and a win is a
beaten worm. In a round of whole games, a win is the bloom.

**`test`**, at the end:

| Field | |
|---|---|
| `round` | The round whose numbers were tested. It is always the last one, never the best-looking one |
| `seeds`, `games`, `wins`, `mean_milestones` | On worlds that neither training nor the checks use |
| `low`, `high` | Where the share of wins would lie over many more worlds, right 95 times in 100 |
| `others` | Wins of three other bots on the same worlds: `untrained`, `by_hand`, `shipped`. Empty if they were not measured on these |
| `times_tested` | Above 1, somebody has trained on after seeing a test. Whoever picks the best of several tests flatters the bot |
