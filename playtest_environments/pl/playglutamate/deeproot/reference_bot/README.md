# Reference bot

Plays the whole of Deeproot on its own, seeing only what `observe()` gives. With its numbers (`DEFAULTS`) set by
hand it wins 34 of the 60 seeds from 1 to 60. **Nothing here has been trained yet.** Almost every loss is to the
worm.

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/reference_bot/run.py --seeds 1-8
```

**Spoiler:** this folder holds a solution to the tasks that ask for a bot. No task container contains it.
