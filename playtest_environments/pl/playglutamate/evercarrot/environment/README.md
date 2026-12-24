# Evercarrot

A carrot that grows back. Eat it faster than it heals: one living cell is enough for it to start again.

![One cell becomes a carrot with a face. A large round piece is bitten out of its right side, and the carrot closes the hole and gets its face back](../../../../../docs/media/games/evercarrot.webp)

```bash
uv run python -m core.cli play evercarrot
```

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Click or tap to bite. With the keyboard,
the arrows move your mouth and the space bar bites. "Look inside" shows three of the numbers that a cell keeps to itself.

## How it grows

Nothing in the game draws a carrot. Each of the 24 by 24 cells holds 12 numbers, feels only its eight neighbours, and follows the
same small net. No cell knows where it is, and only about half of them act in a step, by chance. The 3,136 numbers of the net were
found by training, and they are all that makes a carrot of it.

The idea is from a beautiful article, ["Growing Neural Cellular Automata"](https://distill.pub/2020/growing-ca/) by Alexander
Mordvintsev, Ettore Randazzo, Eyvind Niklasson and Michael Levin (2020). The carrot, the code and the net are our own.

**Train one yourself**, and watch it learn to heal: [Grow a carrot](../derived_tasks/grow_a_carrot).

## The rules

- The first cell grows for 100 steps. Then you may bite: everything within 4.5 cells is gone.
- The page makes 15 steps in a second. You chew for five of them after each bite.
- You win when no cell lives. After 30 bites you are full, and the carrot wins.

A program that always bites where most cells live, and never waits, won 40 games of 40, in 10 to 17 bites. When it waited six more
steps before each bite, it won 35, and with nine it won none.

## For programs

```bash
uv run python -m core.cli play evercarrot --moves "ULB RRB W"    # U D L R move the mouth, B bites, W waits five steps
```

`evercarrot/env.py` is the game, with actions such as `{"name": "bite", "args": {"x": 9, "y": 8, "wait": 3}}`. `evercarrot/field.py`
is the rule of the cells. It counts in whole numbers, so that Python and the page grow the same carrot from the same chance, which a
test compares cell by cell.

Code and pictures are Apache-2.0.
