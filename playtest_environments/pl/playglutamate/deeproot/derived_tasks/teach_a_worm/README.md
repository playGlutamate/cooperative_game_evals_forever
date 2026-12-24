# Teach a worm

An agent has to **train** something. It gets a young worm that cannot crawl, a simulator that lives a whole life in 5
milliseconds, and two hours. It hands in 109 numbers, the weights of a small fixed network, and nothing else.

**Measures:** setting up a search, telling progress from luck, and spending a time limit well. Its siblings, such as
[Night bot](../night_bot), ask for a program with rules that one can read and repair. Here thinking alone gets part of the way:
the nerves are crossed, one joint is limp and the worm is not told which, and it has no sense of time.

## Train one in a minute or two, and watch it crawl

```bash
uv run python -m core.cli train teach_a_worm
```

No Docker, key or account. A page opens and shows the first worm, whose numbers are dice, beside the best one so far. Both live the same life.
The page is renewed while the training goes on.

![Two worms in dark soil. The first one lies where it was born. The other one, after 6 seconds of training, only turns. After 15 seconds, and again after 57, it crawls to a fruit, eats it and goes for the next](../../../../../../docs/media/teach_a_worm.webp)

*One real training on four cores, with the default seed. All six lives are number 4242, chosen before any worm had lived it, and sped up.
After 58 seconds the best worm took 1.21 bites on the 1,000 open lives below. A machine with fewer cores finds the same worm, later.*

`--rounds 60` trains it further. To see any other worm, give its file of 109 numbers, here the solution:

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm/watch/crawl_page.py \
    playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm/task/solution/numbers.json
```

## The task

| | |
|---|---|
| Tools | `bash` with one CPU, Python 3.12 without extra packages, and `view_image` |
| Collected | `numbers.json`, a list of 109 numbers. No code of the agent is run |
| Pass | Over 600 hidden lives, at least 1.2 bites in a life |
| Reward | Bites in a life divided by 1.2, at most 1 |
| Metrics | Bites in a life, and three lives to watch |

## Why 1.2

Each worm lived the same 1,000 open lives, seeds 5,000,000 to 5,000,999, and then the hidden ones.

| Worm | Open lives | Hidden lives | Passes |
|---|---|---|---|
| Lies still, all numbers 0 | 0.01 | 0.01 | no |
| Random numbers, the best of 200 | 0.09, on other lives | not tried | no |
| [A quick rule](baselines/first_idea.py), as first written | 0.01 | 0.02 | no |
| The same, best of 216 settings | 0.22 | 0.23 | no |
| [A careful design](baselines/by_reasoning.py), without a search | 0.85 | 0.84 | no |
| [Plain search](training/search.py), 40 minutes on one CPU, the worst of 4 | 1.38 | 1.38 | yes |
| The same with two processes, the worst of 3 | 1.53 | 1.50 | yes |
| **The solution**, the best of those 3 | **1.56** | **1.54** | yes |

The 1,000 lives leave these numbers uncertain by up to 0.06. The careful design comes from a second author, an agent that saw only the
simulator. It was allowed to score 25 designs, and also watched single lives that it did not count.

How the plain search gets there, in bites on 300 other lives. These happen to be harder: the same worms score about 0.1 more on the
1,000. Every search and look is in [`curves.jsonl`](training/curves.jsonl).

| Minutes, about | 1 | 2 | 5 | 10 | 20 | 40 |
|---|---|---|---|---|---|---|
| Two processes, 3 searches | 0.87–0.98 | 1.04–1.13 | 1.15–1.27 | 1.24–1.34 | 1.34–1.36 | 1.44–1.45 |
| One CPU in the task's container, 4 searches | 0.12–0.13 | 0.17–0.85 | 0.95–1.11 | 1.15–1.22 | 1.21–1.28 | 1.27–1.36 |

So a search that works needs about 20 of the 120 minutes, and there is time for one that fails. They all use one method, by one
author.

[Another way to search](training/second_search.py), an evolution strategy by another agent, who had read only the instruction and
this page, worked at its first attempt. On the 1,000 open lives its worm took 1.38 bites after 9 minutes with one process, and
another worm 1.44 after 8.5 minutes with four, on a faster machine than the task's container may be.

**No model has attempted the task yet.**

## Sit in the agent's place

```bash
uv run python -m core.cli check teach_a_worm
docker run --rm -it --network none --cpus 1 cge/playglutamate/deeproot/teach_a_worm:workspace bash
```

The first command builds the containers and tests the task. The second opens the agent's workspace, which is gone when you leave.
`python look.py` starts there: it scores the worm, and prints the curve of all your looks.

Without Docker, this trains a worm for ten minutes, writes its curve beside it, and says how to see it crawl. Run it in this folder:

```bash
uv run python training/search.py --minutes 10 --out worm.local.json
```

## How it is graded safely

The grader reads plain numbers and runs its own copy of the simulator. The hidden lives have seeds of 63 bits, drawn before any
worm lived them. They are fixed and this repository is public, so an agent with a network could prepare for them. The
workspace has none.

```bash
uv run python -m core.cli run teach_a_worm --model claude-haiku-5-5
```

**Spoiler:** `task/solution/` holds numbers that pass, and `training/` and `baselines/` ways to find some.
