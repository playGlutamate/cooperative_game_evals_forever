# Reference bot

Plays the whole of Deeproot on its own, seeing only what `observe()` gives. A planner written by hand decides what to
do next, with a path search that walks, digs, climbs and bridges. **How it moves in the fight with the worm is
learned**, and so are the 14 numbers of the plan.

## Results

200 worlds, seeds 3000 to 3199, played once for the final number:

| Bot | Wins | Milestones on average |
|---|---|---|
| From zero: the plan's first guesses, and no idea of the fight | 50 of 200 | 7.35 |
| First bot, everything by hand (`baselines/first_bot.py`) | 105 of 200 | 7.80 |
| Today's bot, untrained, with the hand-written fight (`baselines/hand_fight.py`) | 111 of 200 | 7.97 |
| First try of another author, untrained (`baselines/first_try.py`) | 118 of 200 | 6.62 |
| **Trained** | **188 of 200** | **8.79** |

The first row is where training starts. It is weaker than the hand-written bots because its weights for the fight
are all 0. The honest measure of what training gave is the last row against today's bot with the
hand-written fight. The first try of another author uses up its 60 seconds in some worlds, so its row can differ a little
from machine to machine.

## Training

`train.py` uses the cross-entropy method: try 64 variations, keep the best 12, narrow down, repeat. Twelve rounds
tune the 24 weights of the fight on games saved at the moment the worm wakes. Four rounds then tune all numbers on
whole games. It took 34 minutes on four cores.

- Training uses seeds 1000 to 1999, the curve 2000 to 2059, the final test 3000 to 3199.
- `training/curve.json` has the wins after every round, and `training/checkpoints/` the numbers. The curve jumps
  early, from 9 to 34 of 60 after one round, and is noisy later on.
- The shipped `params.json` is the checkpoint with the most wins on the curve's seeds, the later one of equals: round
  15, with 58 of 60. Round 16 fell back to 55.
- Ten rounds of whole games were planned. We stopped after four, because each took up to ten minutes.
- `training/comparison.json` has the table above, the same for the curve's seeds, and what each bot died of.

On seed 4242, recorded in `environment/films/`, the untrained bot loses to the worm. The checkpoint after one round
wins in 1,757 steps, and the shipped one in 2,215: better over many worlds does not mean faster in each.

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/reference_bot/run.py --seeds 1-8
uv run python playtest_environments/pl/playglutamate/deeproot/reference_bot/evaluate.py --seeds curve
uv run python playtest_environments/pl/playglutamate/deeproot/reference_bot/train.py --quick
```

**To watch it learn on your own machine:** `uv run python -m core.cli train deeproot`. That bot, `wishes.py`,
learns the whole plan too, starting from dice. With `--only fight` it is the bot of this page, trained with the method of this page in
smaller steps. [TRAINING.md](TRAINING.md) says what to expect of both.

## Two bots in one world

`pair.py` has four ways of sharing the fight when the worm can only be hurt together, `train_pair.py` trains each
with the same budget, and `evaluate_pair.py` compares them on 200 worlds: 0 wins for two that ignore each other, 35
for a coin toss, 61 for fixed parts without words, and 111 for the pair that talks. On the curve's 40 seeds that pair
won 29, so the choice of the best round flattered it. Before any training the four win 0, 35, 17 and 92. Data: `training/pair/`. Seed 4242, chosen before it was played:
`run_pair.py agreeing --seed 4242` wins and `knowing` loses, both recorded in `environment/films/`.

## Beside a person

`partner.py` plays with a person in the live game ([how](../environment/web/README.md#play-with-the-bot)). It is the pair that talks, with
other manners: it stays near, protects the person, leaves the firsts to them for 40 steps, and never wakes the worm unasked. In the fight it
strikes and the person holds the root, unless they want it the other way round.

How much it helps, in 100 worlds (seeds 23000 to 23099), with scripted people beside it:

| Wins of 100 | Alone, in a world for one | With the bot, which strikes | With the bot, which holds the root |
|---|---|---|---|
| Skilful: our bot's plan, no mistakes, dodges the worm | 93 | 67 | 34 |
| Ordinary: a quarter of the steps wasted, does not dodge | 1 | 63 | 5 |
| Clumsy: half of the steps wasted, does not dodge | 0 | 22 | 0 |

So it helps those who need it. A world for two is harder, as one fall ends the game for both, and somebody who plays without mistakes does
better alone. The clumsy person reaches 1.1 milestones alone and 6.1 with the bot. These people are scripts, and real ones have not been
measured. `evaluate_partner.py` plays this again, and `training/pair/partner.json` has what ended the lost games.

**The first night.** Some 100 steps before dusk the bot calls "Night comes. Follow me down!", digs a stair to a small room, and closes it
behind you both until the morning. If you do not come, it stays at your side as a guard, and it leads the way again if you set out late.
"Go on" after the call ends this. The code is `shelter.py`.

Who lived through that night, in 100 worlds that were not used while it was written (seeds 24300 to 24399), with scripted beginners who
only walk:

| Lived, of 100 | Without the shelter | With it |
|---|---|---|
| Walks to the bot when it calls | 22, as it did not call | 100 |
| The same, but sets out only after dusk | 22, as it did not call | 100 |
| Stands still, whatever the bot says | 22 | 79 |
| Walks after the bot all day | 92 | 99 |

`evaluate_first_night.py` plays this again, and `training/pair/first_night.json` has the details.

The shelter does not decide the whole game. Wins with the bot striking, in the 100 worlds above and 100 others (seeds 24100 to 24199):
skilful 140 of 200 without the shelter and 136 with it, ordinary 126 and 123, clumsy 48 and 53. All of that may be chance.

**Spoiler:** this folder holds a solution to the tasks that ask for a bot. No agent's container contains it, except
for the damaged copy in [Fix the bot](../derived_tasks/fix_the_bot) and the single bot in
[Two bots, one world](../derived_tasks/two_bots_one_world).
