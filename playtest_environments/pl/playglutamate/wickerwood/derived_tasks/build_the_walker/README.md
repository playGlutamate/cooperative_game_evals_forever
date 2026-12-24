# Build the walker

An agent gets the source and the rules of [Wickerwood](../../environment), a deck-building roguelike, and a bot that does nothing
useful. It has to write one that crosses woods it has never seen and beats the Feller at the end.

**Measures:** long-horizon bot building, in a game of chance. Nothing in the workspace says how well a bot plays, and one
walk says little: a good bot loses some woods and a bad one wins some. The agent has to decide what to measure and on how
many woods, and find out which of about 150 choices lost a walk.

| | |
|---|---|
| Tools | `bash` in a container with the game's rules and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The bot beats the Feller in at least 42 of 60 hidden woods |
| Reward | Half for the share of all floors cleared, half for the share of woods won |
| Metrics | Wins, how many walks ended on each floor, and every walk's floors, picks and problems |

It is the sibling of Deeproot's [Build the bot](../../../deeproot/derived_tasks/build_the_bot). There a bot has to find its way in
space through thousands of steps. Here there are few steps, every one is a decision, and luck hides how good it was.

## Why 42 of 60

These were measured on seeds that no training or tuning had used, 1001 to 1200, and 1001 to 1100 for the untuned bot:

| Player | Won | Chance to pass, if it wins that often |
|---|---|---|
| `random` and `greedy` from the [baselines](../../baselines) | 0 of 200 | none |
| The solution before training, with numbers set by hand | 55 of 200 | below 0.01% |
| `search` from the baselines | 66 of 200 | below 0.01% |
| An untuned bot of 86 lines, written in an attempt at this task | 53 of 100 | 0.5% |
| A bot that wins 7 of 10 | not a real bot | 56% |
| **The solution, trained** | **170 of 200** | 99.9% |

The mark was 18 of 30 at first. The untuned bot then won 17 of the 30, so a sensible program written once came too close. With
60 woods luck decides less, and an agent has to measure its bot and improve it. In the hidden woods the solution wins 48 of 60;
the mark and the seeds were fixed before it played them. The untuned bot was written by one of the agents that work on this
repository, to test the task. It is not a rollout, and no model has a posted attempt yet.

## The solution

It plays each turn out in six imagined futures, and otherwise goes by numbers: what each card, charm and place is worth.
`training/train.py` tuned those numbers with the cross-entropy method, 25 rounds in 27 minutes on four CPU cores.

- `training/curve.jsonl` has the numbers after every round and the wins on 400 woods of their own: 99 at the start, 323 at the
  end. The shipped numbers are the last round's, which has the highest score on the curve.
- To be quick, training plays with one imagined future for each turn, so its wins are not those of the table above.
- The change is in the numbers alone. The code of the first and the last bot is the same.

- `training/comparison.json` has the wins of the table above.

`training/record.py` recorded the bot before and after training in two woods, seeds 4242 and 4243. Each was fixed before anybody
saw it played, and no third one was tried. In 4242 both lose: the untrained one on floor 17, and the trained one on floor 20, with
the Feller at 79 of 165 bark. In 4243 both win. So these two walks do not show which bot is better. The 200 woods do.

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/training/evaluate.py
```

**Spoiler:** `task/solution/` and `training/` hold a winning bot. No agent's container contains them.

## How it is graded safely

The game runs in the verifier. The bot runs in its own process for each wood, as a throwaway user in a second root filesystem,
and gets only what `observe()` returns. A test swaps the hidden cards and the luck to come at every step of many walks, and
the observation must stay the same. The seeds have 63 bits, so no bot can find them by making woods until one looks the same.
`jail.py` and `play_bot.py` come from Deeproot's Build the bot.

We ran hostile bots in the real grader. They tried to read the seeds, the game and the verdict, write files, start processes
and threads, open the network, become root, send answers before being asked, flood the grader, never answer, use too much memory,
close their output and live on, and submit links to the grader's own files. None got anything.

**Weak spot:** the seeds are fixed and this repository is public. An agent with access to the network could prepare for these
sixty woods; the workspace has none.

## Watch an attempt

`core.cli replay build_the_walker` opens an attempt, once one has been posted: all sixty walks of the bot that was handed in beside
those of the bot that it began with, each as a light where it ended. The record has every pick of the walk that came furthest, so
that one plays on the game's own page. The submitted bot itself never runs on your machine.

```bash
uv run python -m core.cli check build_the_walker
uv run python -m core.cli run build_the_walker --model <model>
```
