# Design a level

![Six sheep, all numbered 1, in a small walled field](six_ones.png)

*Six Ones. The pen wants sheep 3, then 2, then 1, and every sheep is a 1. Two sheep pushed against a wall become one. It can
be done in 25 moves.*

You design a level in a text file. You write no Python, and need no Docker and no account for a model. A program then proves that your level can
be won and finds the shortest way.

Play the one above first. You need [uv](https://docs.astral.sh/uv/) and a copy of the repository. From its root:

```bash
uv sync
cd playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels
uv run python level.py play pl/playglutamate/six_ones.txt
```

## Make yours

1. In this folder, make `<first two letters>/<your github name>/<level>.txt`, all in lowercase. Put this in it, with your
   name, and change it as you like:

   ```
   ; title=First Steps
   ; by=yourname
   ##############
   ##..........##
   ##..s1..s3..##
   ##@...s2..P.##
   ##..........##
   ##############
   ```

2. Play it: `uv run python level.py play yo/yourname/first_steps.txt`. After a change, reload the page and click your level under the
   board. If something is wrong with the file or its folder, its card says what.
3. Check it: `uv run python level.py check yo/yourname/first_steps.txt`

Your level is already in the game: look under the board, where it stands beside the others with your name on it. Once your pull
request is merged, it stands there for everyone who plays.

Every tile is two characters:

| Write | For |
|---|---|
| `@.` | The carrot, exactly one |
| `s1` to `s9` | A sheep with that number |
| `P.` | The pen, exactly one |
| `##` `~~` `..` | Wall, water, grass |

A level is at most 16 tiles wide and 12 high. The [rules of the game](../environment/README.md#rules) are short. The
one that makes good puzzles: when a line of sheep cannot move, the last two merge and their numbers add up.

`check` says:

```
ok   Six Ones, by playGlutamate
     shortest win: 25 moves
     at 4 of those moves, a wrong step ruins the level
```

It keeps the answer to itself unless you add `--spoil`. If your level cannot be won, it says so, and names
any sheep that is stuck. Columns and rows count from 1 in the top left corner, walls included. A large open field with
many sheep has too many positions to search, so start small: a field of 5 by 4 is plenty.

## Share it

You can do this in the browser, without git:

1. Sign in to GitHub and open
   [a new file in this folder](https://github.com/playGlutamate/cooperative_game_evals_forever/new/main/playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels).
   GitHub offers to make your own copy of the repository, a fork. Say yes.
2. Type `yo/yourname/first_steps.txt` as the name, with your own names, and paste your level.
3. Press **Commit changes**, then **Propose changes**, then **Create pull request**.

Levels here are for fun, so say in a sentence what the idea is. To show it off,
`uv run python level.py gif <level> my_level.gif` films a shortest win. Leave the film out of the commit: it gives the
answer away.

Is yours meant to be as long as possible? Then [beat the record](../derived_tasks/cruel_level/README.md#beat-the-record).

By sharing a level you put its text under the repository's [Apache-2.0 license](../../../../../LICENSE). The sprites
in pictures and films of it stay under [CC BY-NC 4.0](../environment/assets/LICENSE.md): no commercial use.

The levels by playGlutamate here were found by a program that tried random fields and kept the most surprising ones. We
would much rather have yours.
