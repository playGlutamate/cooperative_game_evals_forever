# Design the cruellest level

Carrot Count Sheep is a small puzzle game about pushing numbered sheep into a pen in the right order. Its first level
can be won in 21 moves. Design a level that can be won, but **whose shortest possible win takes as many moves as you can
manage**. You need **300 or more** to pass, and every move beyond that raises your score.

You are graded on the shortest win that exists, not on one you have in mind. A program checks every position that can be
reached, so a level with an overlooked shortcut is worth only the shortcut.

## What you have

- `game/carrot_count_sheep/engine.py`: the rules, in Python.
- `game/levels/level_01.txt`: the first level.
- `judge level.txt`: the program that grades you, with its source in `judge.cpp`. It prints the shortest win, or what
  is wrong with the level.
- Python and `g++`. You have one processor, no network and one hour. A command is stopped after two
  minutes unless you ask for more, up to ten, so run longer work in the background.

```
$ ./judge game/levels/level_01.txt
{"moves": 21, "positions": 87555, "solution": "URURRRULULDDULLDLDRRR"}
```

## The rules

The carrot moves one cell up, down, left or right. Walls, water and the edge of the level are solid.

- **Pushing.** Walking into a sheep pushes it, along with any sheep lined up behind it.
- **Merging.** If the line is blocked and has two or more sheep, the last two become one, with the sum of their
  numbers. The rest of the line moves up. A single blocked sheep does not move.
- **The pen** takes sheep in countdown order: with `countdown=3`, a sheep numbered 3, then 2, then 1. Any other sheep in
  the pen loses the level.
- **Winning.** The carrot can enter the pen only when the countdown is finished, and that wins. Sheep may be left over.

## What to deliver

`/workspace/level.txt`, in the game's own format: one line per row, two characters per cell, every row equally long.

| Cell | Meaning |
|---|---|
| `##` | wall |
| `~~` | water, which works like a wall |
| `..` | grass |
| `P.` | a pen |
| `@.` | the carrot |
| `s1` to `s9` | a sheep with that number |

A first line `; countdown=N` sets where the countdown starts, from 1 to 9. Without it, it is 3.

Limits: at most 8 by 8 cells, exactly one carrot, at most 4 sheep, at most 1024 bytes. If more than 20 million
positions can be reached before a win, the level cannot be checked and scores nothing. `judge` tells you.

## Grading

You pass if the shortest win takes 300 moves or more. The score is the number of moves divided by 600, and at most 1.
Only the file that is there when you finish counts, so save your best level as you go.
