# Reference bot

Plays the whole of Deeproot on its own, seeing only what `observe()` gives. **In progress:** `train.py` is being run,
and its numbers, curve and checkpoints are not here yet. Until then the bot uses its untrained `DEFAULTS`, which won
9 of the 60 seeds from 2000 to 2059, and the tests that need the trained numbers fail.

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/reference_bot/run.py --seeds 1-8
```

**Spoiler:** this folder holds a solution to the tasks that ask for a bot. No task container contains it.
