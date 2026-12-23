# First contributions

Small jobs with a clear end. You do not need permission: pick one and open a pull request. If it will take more than an
evening, open an issue first so that nobody else does the same. If a job is done, delete it from this page in the same
pull request.

## No code

**Playtest a game.** Play one [from the README](../README.md#try-it) before you read anything else about it, then fill in a
[playtest report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml). The
moment you got confused is the most useful part.

**Design a level.** Draw it in a text file, and a program proves that it can be won.
[Here is how](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md), with a puzzle to beat first.

**Beat a record.** Design a level whose shortest win is as long as possible. The one to beat takes 341 moves, and a simple
search program found it. By hand or with a program of your own, [here is how to enter](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/README.md#beat-the-record).
Measuring a level needs a C++ compiler.

**Set it up on Windows or macOS.** Our automatic checks there cover only the first steps, and nobody has
followed the README by hand. Follow the README on your machine, then
[report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml) the first thing that
fails, or fix the sentence that misled you.

## A little code

For all three, open a recorded game to work on. It needs no Docker, key or account:

```bash
uv run python -m core.cli replay playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p/rollouts/claude-opus-5-6/20261223T060155Z-multi_agent_4p-claude-opus-5-6
```

**Jump to the start or end of a replay.** The arrow keys move one step and Space plays, but Home and End do nothing.
- Where: the `keydown` listener in `core/replay_viewer/viewer.html`.
- Done when: Home shows step 0, End shows the last step, both stop playback, and `docs/rollouts.md` mentions them.

**Link to one moment.** You cannot send someone to the exact step where an agent went wrong.
- Where: `show()` and the last lines of `core/replay_viewer/viewer.html`.
- Done when: a page opened with `#12` at the end of its address starts at step 12, the address follows as you step, and a
  number that is too large or not a number does no harm.

**Show what the agents said in a GIF.** The page shows the messages of a team, but a GIF made with `--gif` leaves them
out, and they are the best part.
- Where: `build_gif()` and `_captioned()` in `core/replay.py`. Each step has a `message`.
- Done when: a new option adds each message below the picture, long ones wrap, every frame has the same size, and
  `tests/test_replay.py` covers it.

## Your own game

One level is enough, and it lives in your own folder. [Put your first game up](first-game.md) shows every step. To test
the idea first, [propose it](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=idea.yml).
