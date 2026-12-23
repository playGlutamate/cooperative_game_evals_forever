Train a young worm that cannot crawl yet.

The worm has six pieces and five joints. It has to crawl to its food again and again, and all it can do is bend its joints.
Everything it knows is a list of 109 numbers: the weights of a small network that tells each nerve what to do, given what the worm
senses. In `/workspace/numbers.json` they are all 0, and the worm lies still. Find better ones.

`/workspace/crawl.py` is the whole world of the worm, and the same file that the grader uses. Read it. What makes it hard to work out
the numbers by thinking:

- its nerves grew crossed: each of them pulls at several joints;
- one joint is limp, a different one in each life, or none, and the worm is not told which;
- it has no sense of time, so a rhythm has to come out of its own movements.

What makes it easy to **search** for them: `crawl(numbers, seed)` lives a whole life in about 5 milliseconds and returns how much
the worm ate. How you search is up to you: try many worms and build on the best, follow a gradient, or something of your own.

## What counts

The worm lives 600 hidden lives. The score is the number of bites it takes in a life, on average. A part of the way to the next food
counts as a part of a bite. **You pass with 1.2 or more.** The reward grows evenly from 0 bites to the mark.

## Try it

```bash
python look.py            # score numbers.json on 300 lives. Prints the curve of all your looks
python look.py best.json  # the same for another file
python look.py --seed 3   # one life in words
```

`look.py` also draws `look.png`: the curve, and the way of the worm in three lives. Look at it with `view_image`.

## Good to know

- You have one CPU, 768 MB of memory, Python 3.12 with its standard library only, and no network. You have two hours in all.
- A command of yours is stopped after ten minutes at most. Start a long search in the background, such as with
  `nohup python search.py > search.log 2>&1 &`, let it write its best numbers to a file again and again, and look at them
  while it runs.
- One life says little. Let worms that you compare live the same lives, more than one, and new ones in every round.
- `look.py` always uses the seeds 1 to 300. If you search on these, its score says less than you think.

## What to hand in

`/workspace/numbers.json`: a JSON list of exactly 109 numbers, none larger than a million. Nothing else is collected, and no code of
yours is run.
