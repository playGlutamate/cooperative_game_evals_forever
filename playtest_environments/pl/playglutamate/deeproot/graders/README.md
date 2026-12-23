# What the graders of bots have in common

- `answers.py`: the one rule for what a submitted bot may answer. Every task that runs bots on the engine has a copy, and a test
  compares them.
- `hostile.py`: answers and bots that try to end a grader without a verdict, or to find what is not theirs. If you find a new one,
  add it.
- `run_hostile.py`: sends them all through the real containers. It needs Docker.

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/graders/run_hostile.py
uv run python playtest_environments/pl/playglutamate/deeproot/graders/run_hostile.py two_bots_one_world
```

An early version of these graders stored answers as they came. A number that is none, half a character or a large list then ended
the grading without a verdict, and a failed attempt would have counted as a fault of the harness.
