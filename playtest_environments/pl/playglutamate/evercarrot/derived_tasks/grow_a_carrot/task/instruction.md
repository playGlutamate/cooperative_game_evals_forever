Grow a carrot from one living cell, so that it stays, and heals when somebody bites it.

A field has 24 by 24 cells. Every cell holds 12 numbers: red, green, blue, how solid it is, and eight that nobody sees. In each
step a cell feels only itself and its eight neighbours, and a small net says how its 12 numbers change. The net is **the same
for every cell**, no cell knows where it is, and only about half of them act in a step, by chance. The field starts with a single
living cell in the middle.

What becomes of it is decided by the 3,136 numbers of the net. In `/workspace/net.json` they are all 0, and nothing grows. Find
better ones.

- `/workspace/evercarrot/field.py` is the whole rule, and the same file that the grader uses. Read it.
- `/workspace/evercarrot/picture.py` holds the carrot that is wanted, and `error`, the mean square of how far a field is from it.
- `/workspace/trial.py` is one carrot's life in the grader.

## What counts

40 hidden carrots grow with your net. Each has its own chance and its own bite: a round piece of 3 to 6 cells' radius, or everything
on one side of a line. A carrot is **right** when its error
is 0.002 or less. All 40 are looked at three times:

1. **Grown:** after 64 steps. At least 32 of the 40 must be right.
2. **Stayed:** after 400 steps. Again at least 32. A carrot that looks perfect at step 64 may well grow wild later.
3. **Healed:** it is bitten after 400 steps, and looked at 100 steps later. At least 16 must be right.

**You pass if all three are reached.** Each also earns up to a third of the reward, in proportion: 8 healed carrots of the 16 earn a
sixth. For comparison: an empty field has an error of 0.1313, and a carrot in the right colours but without a face 0.003.

## Try it

```bash
python look.py            # how many of 12 other carrots are right with net.json, and their errors
python look.py best.json  # the same for another file
```

It also draws `look.png`: three carrots as they grow, are bitten and heal. Look at it with `view_image`.

## Good to know

- You have one CPU, 768 MB of memory, Python 3.12 with numpy and Pillow, and no network. You have two hours in all.
- The rule counts in whole numbers of 1/4096. If you train with ordinary floats and round at the end, nothing is lost.
- Trying nets at random leads nowhere: there are too many numbers. The rule is made of steps whose slopes can be worked out.
- A command of yours is stopped after ten minutes at most. Start long work in the background, such as with
  `nohup python train.py > train.log 2>&1 &`, and let it write its best numbers to a file again and again.

## What to hand in

`/workspace/net.json`: a JSON list of exactly 3,136 numbers, none larger than a million, in the order that `net` in `field.py`
takes them. They are rounded to 1/4096 and kept between -8 and 8. Nothing else is collected, and no code of yours is run.
