# First contributions

Designing a level, beating a record, writing a bot or adding a game? Those are in [CONTRIBUTING](../CONTRIBUTING.md).
You need a copy of the repository first: [Try it](../README.md#try-it) takes three commands.

Here are small jobs with a clear end. You do not need permission: pick one and open a pull request. If it will take more than an
evening, open an issue first so that nobody else does the same. If a job is done, delete it from this page in the same
pull request. New to that? [How to send a change](#how-to-send-a-change) is at the end.

For every job here, plain `uv sync` is enough. `uv sync --all-extras` downloads about three times as much, for running models
and for `mypy`. You can leave `mypy` to our automatic checks.

## No code

**Playtest a game.** Run `uv run python -m core.cli gallery`, pick a game and play it before you read about it. Then fill in a
[playtest report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml). The
moment you got confused is the most useful part.

**Escape from HUSH.** Run `uv run python -m core.cli play hush`, take the submarine yourself, and get all three divers out
without a bite. Our scripted crew needs 17 rounds. 16 is possible, and nobody can do better. Put your number of rounds in a
playtest report, with a picture of the end.

**Set it up on Windows or macOS.** Our automatic checks there pass, but they never open a browser, and as far as we know nobody
has followed the README by hand. Follow the README on your machine, then
[report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml) the first thing that
fails, or fix the sentence that misled you.

## A little code: a game

These need a browser and some JavaScript. Stay inside the `web/` folder: the games' other files are built into tasks, and
changing them would make old results worthless.

**Share a dive.** You escape from HUSH by a hair, close the page, and nobody will ever see it.
- Where: `go()` and `reveal()` in `playtest_environments/pl/playglutamate/hush/environment/web/game.js`. The game has no chance in
  it, so the same orders always give the same dive.
- Done when: a button at the end of a dive copies a short code that holds its orders, pasting a code on the first screen plays that
  dive with the beast shown, and a broken code says so and the page still works.

**Keep a picture of your flight.** A cleared level of Perihelion looks like a poster. You can save it as a video, but not as a picture.
- Where: `playtest_environments/pl/playglutamate/perihelion/environment/web/`. In `clip.js`, `frame()` already draws the title,
  the rings and the aim on a canvas of its own. It draws only while a video is being recorded, so move the drawing into a function
  that both can use. `toBlob()` turns a canvas into a file.
- Done when: a "Save picture" button stands beside "Save clip" after a cleared level, the PNG shows the full trail, the level's
  title and the number of launches, and it also works in a browser that cannot record video.

## A little code: the replays

For all three, open a recorded game to work on. It needs no Docker, key or account:

```bash
uv run python -m core.cli replay multi_agent_4p --model opus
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

## How to send a change

You cannot push to this repository, so you work in a copy of your own and ask us to take the change. For a single text file,
such as a level, the browser is enough: [for Perihelion](../playtest_environments/pl/playglutamate/perihelion/community_levels/README.md#share-it) or
[for Carrot Count Sheep](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md#share-it). For anything else:

1. [Fork the repository](https://github.com/playGlutamate/cooperative_game_evals_forever/fork), which makes your copy on GitHub.
2. Get the copy, and start a branch:

   ```bash
   git clone -c core.longpaths=true https://github.com/<your github name>/cooperative_game_evals_forever
   cd cooperative_game_evals_forever
   git switch -c my-change
   ```

   On Windows, clone into a short folder such as `C:\src`.

   Did you clone ours already? Keep it, and point it at your fork instead:
   `git remote set-url origin https://github.com/<your github name>/cooperative_game_evals_forever`

3. Make the change. For the jobs on this page, `uv run ruff check .` and `uv run pytest tests <the game's folder>` are enough. Leave
   out the folder if you did not change a game.
   The rest runs when you open the pull request.
4. Send it:

   ```bash
   git add <the files you changed>
   git commit -m "Say what changed"
   git push -u origin my-change
   ```

   Git prints a link. Open it and press **Create pull request**. Look through the list of files there: only yours should be in it.

It does not have to be finished or perfect. Say what you are unsure about, and somebody will help.
[What we look at](reviewing.md) is no secret.
