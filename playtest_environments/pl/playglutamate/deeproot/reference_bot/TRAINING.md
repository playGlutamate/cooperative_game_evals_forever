# Train the bot yourself

```bash
uv run python -m core.cli train deeproot               # the whole game, starting from dice
uv run python -m core.cli train deeproot --only fight  # only the fight, with a plan written by hand
```

This trains a bot on your machine, from the start. No Docker, key, account or network. Stop with Ctrl+C whenever you
like: the same command goes on after the last finished round.

## The whole game

The bot has a list of wishes, such as `log`, `stone_pick`, `shut_in_at_night` or `go_below`, and always works on the first one that
is still open. At the start the list is made with dice.

**Learned:** which wishes are on the list, in which order, how much of everything, when to eat, hide and rest, how deep to dig
for ore, and how to move in the fight with the worm.

**Written by hand:** how to find a way, how to do each single thing on the list, that a wish without success is set aside for a
while, that hunger is about food, that a search in vain is about the depth, and to strike a creature within reach.

No recipe is given to it. It finds out by trying, and from what the game says when it refuses:

- Every round makes about 116 new plans: copies of good ones, changed a little with dice.
- Each new plan has one life to learn from. After "ingot needs 1 coal", its bot puts coal before the ingot on its list.
- The best 16 of them, and the 12 plans kept from the round before, then play the same 5 other worlds without changing. The best 12
  are kept.
- A plan scores 1 for each milestone, 0.25 for each kind of thing that it had for the first time, and more for hurting the worm and
  for winning. Dying costs 1.
- Once the plans wake the worm, some rounds train the fight instead.

### What to expect

We fixed the rules first: which random seeds, 30 rounds each, one test each, all reported. The test worlds are the same 200 every time, and no
training used them. The trainer before this one trained with five of the seeds too, to compare. Another agent trained with seed 33, on another machine:

| `--seed` | Won of 200 | The trainer before, won of 200 |
|---|---|---|
| 0 | 148 | 157 |
| 11 | 165 | 149 |
| 12 | 144 | 71 |
| 13 | 154 | 163 |
| 14 | 187 | 68 |
| 33 | 164 | not tried |

**So expect a bot that wins about seven to nine games in ten**, going by six trainings. Chance in the training decides, and a worse one can come.

On the same worlds, bots with a plan written by hand win 50 before training, 111 with a fight written by hand and 188 after a long
training of the fight. So a plan learned from nothing can come close to ours, but often does not.

- **It takes 14 to 19 minutes on four cores**, with the test. The six took 17, 17, 14, 19, 16 and 19 minutes. Most milestones come early: after five
  minutes the first five reached between 6.5 and 7.3 of the 9 on average. Their first wins came after 3½ to 7 minutes.
- **It goes up and down.** Seed 13 won 20 of 24 check worlds after round 24, 7 after round 26 and 21 after round 28. A round compares plans in 5
  worlds, and that is not many. The bot of the last round is tested, not the best one, because picking the best of several tests flatters.
- **A bot can starve.** Once its stock of food was full, it counts as full, and the bot seldom looks for food again. We know of this fault. In a
  trial with the five saved bots, a repair won 15 more of 2,000 games and lost none. We have not trained with it, so it is not in here.
- `--rounds 8` is over in three to five minutes, and shows most of the way. By then the first five had won between 0 and 15 of the 24 check worlds.

[`training/whole_game.json`](training/whole_game.json) has every round of the first five, and the numbers of the bots tested. It has nothing of seed 33. To see one
play: `run.py --checkpoint` with its `numbers` in a file.

**The trainer before.** When a wish did not work out, its bot looked at all its stocks again. Now it looks only at those that the game said were
missing. Before we tried this on seeds 11 to 14, we fixed that both the worst and the mean had to get better, in about the same time. The worst went from 68 to
144 and the mean from 113 to 163. Four seeds say that it is better, but not how much. With other seeds the trainer before won
157 (seed 1), 137 (2), 122 (7) and 61 (21) of the same 200 worlds, and 226 (3) and 348 (4) of 400 others.

## Only the fight

Here the plan is written by hand. **Learned:** how to move in the fight, 24 numbers, all 0 at first. After round 8, training also
changes the 14 numbers of the plan.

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

## What the page shows

![Round 13: dozens of lights move through an island seen from the side, and about half of them get down to the Rootworld](../../../../../docs/media/deeproot_live_map.jpg)

Every new plan of a round is a light in the same world. It moves as that life went, and goes out where it ended. The best then go their ways once
more in gold, while they play in other worlds. When a life reaches a milestone for the first time, a scene from that very life plays:

![The keeper stands among the sparks of the worm, under the words: the first whole life that beats the worm](../../../../../docs/media/deeproot_live_worm.jpg)

![The tree in full bloom, under the words: the first bloom](../../../../../docs/media/deeproot_live_bloom.jpg)

When the last test is over, the page ends with the best life that was filmed, in 40 seconds: only the moments that counted, with cuts between
them. Beside it are the bot before any training and, if another round had the best life, the one of the last round, all at the same step
of their lives. If no filmed life got to the bloom, it is the one that got furthest, and the page says so. `Save as a clip` records it as a
video, in the page itself. To see the film of any round, click on its point of the curve.

![The end of a training: large, the best life fights the worm. Beside it, the bot before training has long fallen](../../../../../docs/media/deeproot_live_ending.jpg)

*The pictures are from one real training on seed 0, whose recorded lines were fed to the page once more to take the pictures. It took 17 minutes and 40
seconds with the test, on four cores. The first life that won came in round 7, after 2 minutes and 54 seconds. The bot of that round still won none of the 24 worlds that
it is checked on, and the one of the next round won four.*

## The folder

`runs/deeproot-training/`, or `runs/deeproot-training-fight/`, holds it all:

| File | What it is |
|---|---|
| `rounds.jsonl` | One line for each event. A program that shows the training needs only this and the films |
| `films/003.json` | The game that the bot played after round 3, as `deeproot-film/1`. Like all games here it ends when nothing new has happened for 1,500 steps |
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
| `settings` | `crowd`: members of a round. `keep`: how many the next round is built on. `checks`, `tests`: worlds for looking and for the test. The others are explained in the trainers |
| `learns` | In two sentences: what is learned and what is written by hand |
| `milestones` | The names of the nine milestones, in order |
| `rounds` | How many are planned. It changes when somebody trains further |
| `check_seeds`, `test_seeds` | The first and the last world of each kind |
| `film_seed`, `cores` | The world of the films, and the processors of this machine |

**`member`**, as soon as one member of a population has played all worlds of the round:

| Field | |
|---|---|
| `round`, `stage` | `stage` is `fight` or `whole game` |
| `member` | Its number. In the training of the whole game the best members play more worlds and get a second line in the same round, which replaces the first |
| `games`, `wins` | In a round of fights, members start where the worm wakes, and a win is a beaten worm. In a round of whole games it is the bloom |
| `score` | What training goes by. Do not compare scores between the two stages, which count differently |
| `damage` | The share of the worm's health that it took away, on average |
| `reached` | Only for whole games: in how many of them it reached each of the nine milestones |
| `life` | Only for the first life of a new plan, which all new plans of a round live in one world. `seed`: the world. `path`: where it was after every `every` steps, as whole blocks [east, up, south]. `end`, `steps`, `by`: where and when it ended, and what killed it, or null. `had`: the milestones it reached, 0 for the first |

**`first`**, once for each milestone, when a whole life reaches it for the first time. The fight rounds do not count, because they begin in the
middle of a life:

| Field | |
|---|---|
| `name`, `round`, `member`, `seconds` | Which milestone, in whose life, and when. `member` is null if it was the bot of the round, in a check world or in its film |
| `seed`, `step`, `film` | The world, the step in which it happened, and the film of that very life: played once more with the same plan and the same chance, up to 60 steps later |

**`round`**, one for each round. Round 0 is the bot before training:

| Field | |
|---|---|
| `round`, `stage` | `stage` is `untrained`, `fight` or `whole game` |
| `seconds` | Time spent on training so far, without the pauses |
| `seeds` | The worlds that the members played |
| `kept`, `best_member` | The numbers of the members that the next round is built on, and the first of them. In the training of the whole game that is the one with the best record over several rounds, and the bot of the round |
| `best`, `mean` | The highest score of a member, and the mean of all |
| `plan` | Only for the whole game: the list of wishes, the first one first |
| `numbers` | The bot after the round, by name |
| `spread` | How widely the next round will search around each number, or how much the kept plans differ in it |
| `check` | The bot after the round, on worlds that training never uses: `seeds` (first and last), `games`, `wins`, `mean_milestones`, and `reached`, the number of worlds for each milestone |
| `film` | The bot after the round in world 4242, which was chosen before anybody had seen it played: `file`, `of`, `seed`, `won`, `milestones`, `steps`. `of` says which bot it is, always the same as in `check`: the `centre` of the search in the training of the fight, and the `best plan` of the round in that of the whole game |

**`stop`**, the last line after Ctrl+C. Its only other field is `further`, the whole command that goes on.

**`test`**, at the end:

| Field | |
|---|---|
| `round` | The round whose numbers were tested. It is always the last one, never the best-looking one |
| `seeds`, `games`, `wins`, `mean_milestones` | On worlds that neither training nor the checks use |
| `reached` | The number of worlds for each milestone |
| `further` | The whole command that trains further in this folder |
| `low`, `high` | Where the share of wins would lie over many more worlds, right 95 times in 100. Two decimals |
| `others` | Wins of three other bots on the same worlds: `untrained`, `by_hand`, `shipped`. Empty if they were not measured on these |
| `times_tested` | Above 1, somebody has trained on after seeing a test. Whoever picks the best of several tests flatters the bot |
