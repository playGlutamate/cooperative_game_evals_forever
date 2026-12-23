Write a program that plays Neapholm, a game about keeping a small island above a rising sea. It has to do well on islands
that it has never seen.

`/workspace/neapholm` is the game's source. `RULES` in `neapholm/text.py` explains it in words, and `make_island(seed)` in
`neapholm/engine.py` makes as many islands as you like. Nothing in a game is hidden or random: the whole tide table is
known on the first day. So your program does not play turn by turn. It sees an island once and hands in its plan for all
24 days.

You have Python 3.12 with its standard library only, one CPU, 768 MB of memory and no network. `PYTHONPATH` is set, so
`from neapholm.engine import make_island` works.

## What your program does

`/workspace/planner/planner.py` holds an example that only sleeps. Make it good. For each island it is started once:

- It reads one line of JSON from standard input: a new island, as `to_json(make_island(seed))` in `neapholm/env.py`
  writes it. `from_json` turns it back into an island.
- It prints a plan on one line: a JSON list of orders such as `["field D5", "comb", "sleep", "learn farmer"]`, at most 1200 of them.
- It may print better plans later, each on a line of its own. **The last complete line counts**, also if the program is
  stopped because its time is up. End every plan with a new line and flush it. If the last complete line is not a valid
  plan, the island gets no plan at all, whatever came before it. Printing more than 4 MB raises an error in your program.

Orders are carried out one after another. One that is not possible at that moment is skipped. If the plan ends early,
everybody sleeps until the game is over.

## How it is graded

Your program plans for 12 islands from seeds that we do not tell you, in a new process for each. It has **10 seconds** for
an island, with the start of Python included, and 512 MB of memory. It cannot write files, open the network, or start
threads or other processes. Only the folder `/workspace/planner` is there, and it is the current folder. **The game's source
is not there**: if your program needs any of it, put a copy into your folder, up to 200 files and 20 MB together.

An island counts as many people as wake up there after the 24th night, and 0 if nobody does. **You pass if the 12
islands have 20 people or more on average, and at least one of them has 25, which wins that game.** The reward is that
average, out of 50.

The grader's computer may be slower than this one, so leave some room. Nobody will tell you how well you are doing: make
islands of your own and measure.
