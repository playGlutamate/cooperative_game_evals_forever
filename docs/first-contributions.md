# First contributions

Small jobs with a clear end. You do not need permission: pick one and open a pull request. If it will take more than an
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

**Design a level.** Draw it in a text file, and a program proves that it can be won.
[Here is how](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md), with a puzzle to beat first.

**Beat a record.** Design a level whose shortest win is as long as possible. The one to beat takes 341 moves, and a simple
search program found it. By hand or with a program of your own, [here is how to enter](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/README.md#beat-the-record).
Measuring a level needs a C++ compiler.

**Set it up on Windows or macOS.** Our automatic checks there cover only the first steps, and nobody has
followed the README by hand. Follow the README on your machine, then
[report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml) the first thing that
fails, or fix the sentence that misled you.

## A little code: a bot

**Write one that plays.** [Your first bot](first-bot.md) goes in seven small steps from a bot that does nothing to one that beats
our `greedy` player at a card game. No Docker, key or account.

## A little code: the games

These two need a browser and some JavaScript. Stay inside the `web/` folder: the other files of these games are built into
tasks, and changing them would make old results worthless.

**Share a dive.** You escape from HUSH by a hair, close the page, and nobody will ever see it.
- Where: `go()` and `reveal()` in `playtest_environments/pl/playglutamate/hush/environment/web/game.js`. The game has no chance in
  it, so the same orders always give the same dive.
- Done when: a button at the end of a dive copies a link that holds its orders, opening that link in a running game plays the dive
  with the beast shown, and a broken link says so instead of stopping the page.

**Keep a picture of your flight.** A cleared level of Perihelion looks like a poster. You can save it as a video, but not as a
picture.
- Where: `playtest_environments/pl/playglutamate/perihelion/environment/web/`. `clip.js` already draws a frame with the title on a
  canvas of its own, and `toBlob()` turns a canvas into a file.
- Done when: a button beside "Save clip" appears after a cleared level and saves a PNG with the full trail, the level's title
  and the number of launches.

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

## Your own game

One level is enough, and it lives in your own folder. [Put your first game up](first-game.md) shows every step. To test
the idea first, [propose it](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=idea.yml).

## How to send a change

You cannot push to this repository, so you work in a copy of your own and ask us to take the change. For a single text file,
such as a level, [the browser is enough](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md#share-it). For anything else:

1. [Fork the repository](https://github.com/playGlutamate/cooperative_game_evals_forever/fork), which makes your copy on GitHub.
2. Get the copy, and start a branch:

   ```bash
   git clone https://github.com/<your github name>/cooperative_game_evals_forever
   cd cooperative_game_evals_forever
   git switch -c my-change
   ```

   Did you clone ours already? Keep it, and point it at your fork instead:
   `git remote set-url origin https://github.com/<your github name>/cooperative_game_evals_forever`

3. Make the change, and run the [checks](../CONTRIBUTING.md#add-your-game) you can.
4. Send it:

   ```bash
   git add <the files you changed>
   git commit -m "Say what changed"
   git push -u origin my-change
   ```

   Git prints a link. Open it and press **Create pull request**. Look through the list of files there: only yours should be in it.

It does not have to be finished or perfect. Say what you are unsure about, and somebody will help.
