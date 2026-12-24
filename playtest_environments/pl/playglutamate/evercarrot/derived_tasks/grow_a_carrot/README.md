# Grow a carrot

An agent has to **train** something that is alive in a small way. It hands in 3,136 numbers. Every cell of a field follows them, and
together they must grow from one cell into a carrot, stay one, and heal after a bite.

**Measures:** writing a training by slopes, backwards through many steps and without a library for it, and thinking about what the net
must practise. Its relative [Teach a worm](../../../deeproot/derived_tasks/teach_a_worm) can be solved by trying numbers at random and
keeping the better ones. Here there are too many numbers for that.

## Train one, and watch it learn to heal

```bash
uv run python -m core.cli train grow_a_carrot
```

No Docker, key or account. A page opens, and after a minute the first carrot grows. Then they stand side by side, one for each stage of
the training. **Click one: all of them are bitten at the same place.** All 45 rounds took
34 minutes on one core here. After about 20 minutes the first ones healed. When you stop it with Ctrl+C, the same command goes on
later.

![Six carrots grow side by side from one cell and are bitten. The first is a cloud that spreads, the second a blur. The later ones close the hole, and the last ones get their face back](../../../../../../docs/media/grow_a_carrot.webp)

*One real training with the default seed: the nets after rounds 1, 4, 11, 20, 32 and 45, at minutes 1, 3, 8, 15, 24 and 34. All six carrots live
the same life, and the film shows their first 200 steps.*

## The task

| | |
|---|---|
| Tools | `bash` with one CPU, Python 3.12 with numpy and Pillow, and `view_image` |
| Time | Two hours, 150 turns |
| Collected | `net.json`, a list of 3,136 numbers. No code of the agent is run |
| Pass | Of 40 hidden carrots, 32 are right after 64 steps, 32 after 400, and 16 again 100 steps after a bite |
| Reward | A third for each of the three, in proportion when it is not reached |
| Metrics | The three counts, the three average errors, and six carrots to watch |

A carrot is right when its error, the mean square over all cells and four colours, is 0.002 or less. An empty field has 0.1313, the
best oval in one colour 0.0364, and a carrot in the right colours without a face 0.003.

## Why these marks

[`train.py`](training/train.py) trains for an hour on one core. It practises on fields that keep what became of them, so that a net
learns to stay, and bites some of them, so that it learns to heal. We chose the marks from 60 other carrots and only then ran the
grader. These are the trainings
with the final picture, rule and marks, and how many of the 40 hidden carrots were right. Each took an hour, except one:

| Training | Grown, 32 needed | Stayed, 32 needed | Healed, 16 needed | Passes |
|---|---|---|---|---|
| `train.py`, seed 5, **the solution** | 39 | 39 | 35 | yes |
| `train.py`, seed 6 | 39 | 32 | 12 | **no** |
| `train.py`, seed 7 | 38 | 40 | 37 | yes |
| Its earlier version, seeds 1 to 4 | 39, 39, 40, 39 | 39, 39, 40, 40 | 32, 28, 32, 27 | yes, all four |
| The training with the page, 34 minutes | 40 | 40 | 33 | yes |
| The earlier version, `--without bites` | 39 | 39 | 1 | no |
| The earlier version, `--without pool` | 40 | 1 | 1 | no |

The earlier version bit two fields of eight instead of four, and had no very small steps at the end.

So an hour is usually enough, not always. We fixed the marks before seeds 6 and 7 were done, and left them. `look.py` shows an agent the same
shortfall, and there is a second hour.

A net that never practised staying grows wild, and one that was never bitten does not heal. So each of the three looks asks for
something of its own. Counting is fairer than an average: after a large cut, a few carrots of a good net grow wild, and their errors
are a hundred times larger than the others.

How the training with the page got there, on the 60 other carrots:

| Minutes | 15 | 19 | 23 | 26 | 30 | 34 |
|---|---|---|---|---|---|---|
| Grown | 0 | 2 | 37 | 58 | 54 | 58 |
| Stayed | 0 | 58 | 58 | 60 | 60 | 60 |
| Healed | 0 | 20 | 43 | 49 | 48 | 44 |

For a quarter of an hour no carrot is right, although the errors fall all the time. That is why `look.py` prints the errors too.

What we do not know: all these trainings use one method, by one author, who knew the article below. They ran outside the task's
container. In it, with its limits, we only ran the first three minutes, which went as fast. **No model has attempted the task yet.**

## Sit in the agent's place

```bash
uv run python -m core.cli check grow_a_carrot
docker run --rm -it --network none --cpus 1 cge/playglutamate/evercarrot/grow_a_carrot:workspace bash
```

The first command builds the containers and tests the task. The second opens the agent's workspace, which is gone when you leave.
`python look.py` starts there: it counts 12 carrots and draws three.

To see any net, give its file, here the solution:

```bash
uv run python playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/watch/learning_page.py \
    playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/solution/net.json
```

## How it is graded safely

The grader reads plain numbers and grows the carrots with its own copy of the rule. It refuses anything that is not 3,136 finite
numbers. The hidden chances and bites were drawn before any carrot had lived them. They are fixed and this repository is public, so an
agent with a network could prepare for them. The workspace has none.

```bash
uv run python -m core.cli run grow_a_carrot --model claude-haiku-5-5
```

## Where the idea comes from

["Growing Neural Cellular Automata"](https://distill.pub/2020/growing-ca/) by Alexander Mordvintsev, Ettore Randazzo, Eyvind Niklasson and
Michael Levin (2020). The pool of old fields and the bites are their ideas. A model may well know the article, so the task asks whether it can
do this again with numpy, on one core and in two hours, more than whether it finds the idea. The carrot, the rule in whole numbers, the trainer
and the pages are our own.

**Spoiler:** `task/solution/` holds numbers that pass, and `training/` the way to find some.
