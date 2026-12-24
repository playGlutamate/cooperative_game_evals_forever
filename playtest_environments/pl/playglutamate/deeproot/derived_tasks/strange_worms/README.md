# Strange worms

Every worm here has habits of its own: when its shell is soft, how far it bites, how long each phase lasts. The agent writes a
**learner**. In the grader it meets 240 worms that nobody has seen, may practise with each for 300 steps, about three fights,
and then has to know how to beat it.

**Measures:** learning on a budget. The budget cannot be got around: the grader has the worms and counts the steps, and the
learner is told only whether a fight was won and how long it took. Preparing is allowed and wanted. The agent has the generator of
the worms, and can study as many as it likes beforehand.

| | |
|---|---|
| Tools | `bash` in a container with the fights, the engine and Python 3.12 |
| Collected | The folder `learner/` |
| Pass | At least 0.64 of the 4,800 fights that count are won |
| Reward | The share that is won |

## What decides it

[`learners.py`](learners.py) sends simpler learners through the grader's own code. Each met the same 400 worms, which are neither
the hidden ones nor any that the solution has studied or been chosen by:

| Learner | Fights won |
|---|---|
| Blind trial and error | 0.03 |
| Fixed numbers, the best on average, and no practice | 0.20 |
| Sensible trial and error, without having studied any worm | 0.23 |
| Has studied 200 worms, but always practises with the same tactics | 0.44 |
| Has studied them, and practises with tactics at random | 0.53 |
| Has studied them, and goes through the tactics in turn | 0.59 |
| **Has studied them, and picks each practice fight by what it knows so far** | **0.69** |

The standard error is about 0.02. The last four are the same learner and differ only in how they spend the 300 steps.

- **How much there is to spend matters.** In a first version the budget was 600 steps, and the way of spending it made next to no
  difference: 0.71 against 0.69 at random. Whoever has plenty can be careless.
- On the hidden worms the solution wins 0.707.
- The mark of 0.64 lies between the last two rows. By chance, the solution would miss it on about 2 of 100 other sets of 240 worms,
  and the one that goes in turn would pass on about 4.
- Numbers written by hand do not come close, because no tactics suit every worm.

## How it is graded safely

As in [Build the bot](../build_the_bot): each lesson is a new process, as a throwaway user in a second root filesystem without the
engine, the worms or the seeds. It cannot write files, so it cannot carry anything from one worm to the next. The luck of the fights
that count does not depend on what was practised.

Nonsense ends a lesson, never the grading. [`graders/run_hostile.py`](../../graders) sends a list of hostile answers and bots
through this grader.

**Weak spot:** the seeds are fixed and this repository is public.

The fights use Deeproot's engine, with rules for the worm that exist only in `task/shared/strange.py`. After a change to that file or
to the engine, run `study.py` and then `learners.py` again.

No model has been run on this task yet.

**Spoiler:** `study.py` and `task/solution/` hold the solution.

```bash
uv run python -m core.cli check strange_worms
uv run python -m core.cli run strange_worms --model <model>
uv run python -m core.cli replay strange_worms
```

The last command opens an attempt, once one has been posted: its share of the fights among the learners above, and one lesson of
our own learner in 3D, with what no learner is told. The record holds no fights of a graded learner, and a submitted one never runs
on your machine.
