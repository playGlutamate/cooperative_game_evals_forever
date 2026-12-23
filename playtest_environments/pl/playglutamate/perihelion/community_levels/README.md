# Design a level

![A comet loops around a red planet and threads four rings](slipknot.jpg)

*Slipknot, won. One throw threads all four rings.*

You place planets and rings in a text file. You write no Python, and need no Docker and no account for a model. A program
then checks that a person can win your level, and says what to change if not. Your level then stands in the game with your
name on it, for everyone who plays.

## The quick way: on the page

Press **Levels**, then **Make your own**. Drag empty space to throw, then lay the rings on the trail. Planets and the comet can be
moved too. When you have won your level, **Share** copies a link that holds all of it, so a friend can play it at once. **Copy as
text** gives you the file for [Share it](#share-it) below, with your winning throw in it.

The rest of this page is for doing it in a text file, with programs that place the rings and check the level.

## Try it

Play one first. You need [uv](https://docs.astral.sh/uv/) and a copy of the repository. From its root:

```bash
uv sync
cd playtest_environments/pl/playglutamate/perihelion/community_levels
uv run python level.py play pl/playglutamate/music_box.txt
```

## Make yours in a file

1. In this folder, make `<first two letters>/<your github name>/<level>.txt`, all in lowercase. Put this in it, with your
   name, and move the planets as you like:

   ```
   title=First Steps
   by=yourname

   start x=150 y=450
   planet ember x=700 y=400 size=70
   moon frost x=700 y=400 distance=260 size=28 period=12
   ```

2. Find places for the rings: `uv run python level.py rings yo/yourname/first_steps.txt`. It looks for long flights that a
   person can repeat, and prints rings along up to three of them. Put one set in your file, then change it as you like.
3. Play it: `uv run python level.py play yo/yourname/first_steps.txt`, and open the address that it prints. After a change,
   reload the page.
4. Win it yourself. The page then shows a line such as `win angle=52 power=31.5`. Put it in your file: it proves that the
   level can be won, and players who are stuck get true hints from it. If you use a set from step 2, it has this line.
5. Check it: `uv run python level.py check yo/yourname/first_steps.txt`

Your level is already in the game: press **Levels**, where it stands beside the others with your name on it. If something is
wrong with the file, its card says what. Once your pull request is merged, it stands there for everyone who plays.

The picture is 1600 wide and 900 high. `x` counts from the left and `y` from the top.

| Line | What it is |
|---|---|
| `start x= y=` | Where the comet waits |
| `planet <look> x= y= size=` | A planet. Looks: `ember`, `tide`, `rose`, `gold`, `moss`, `frost` |
| `moon <look> x= y= distance= size= period=` | A moon that circles the point `x`, `y`, one round in `period` seconds. A minus sign turns it clockwise. `phase=90` starts it at the top |
| `ring x= y=` | A ring to thread, 48 in size. `size=60` makes it easier |
| `win angle= power=` | Your winning throw |
| `first angle= power=` | Where the aim starts. Best is a throw that threads one ring and misses the rest. `rings` prints one too |
| `; anything` | A note, which the game ignores |

A larger planet pulls harder. `weight=2` on a planet or moon doubles its pull, and `weight=0.5` halves it. A level has up to 6
planets and moons, and up to 8 rings.

`check` says:

```
ok   Slipknot, by playGlutamate
     4 rings, and your throw threads them all
     room for a thumb: 75 of 441 throws next to a win also win
     29 of 10,080 different throws win. The game's own levels have 38, 19 and 8
```

The third line asks whether it takes a steady thumb or only luck. The program moves your thumb by up to 10 pixels on a phone, and
60 of the 441 throws have to win. The last line says how hard a win is to find: the fewer, the harder.

If your level cannot be won, `check` names the ring that no comet reaches, or says how close the best throw came.
`check --spoil` also prints the win with the most room.

## Share it

You can do this in the browser, without git:

A level made on the page has only been won, not checked: we run `check` on it before it goes in.

1. Sign in to GitHub and open
   [a new file in this folder](https://github.com/playGlutamate/cooperative_game_evals_forever/new/main/playtest_environments/pl/playglutamate/perihelion/community_levels).
   GitHub offers to make your own copy of the repository, a fork. Say yes.
2. Type `yo/yourname/first_steps.txt` as the name, with your own names, and paste your level.
3. Press **Commit changes**, then **Propose changes**, then **Create pull request**.

Levels here are for fun, so say in a sentence what the idea is. To show it off, win it and press **Save clip**. The film gives the
answer away, so leave it out of the commit.

By sharing a level you put its text under the repository's [Apache-2.0 license](../../../../../LICENSE).

For the levels by playGlutamate here, we placed the planets, and `level.py rings` laid the rings. We would much rather have yours.
