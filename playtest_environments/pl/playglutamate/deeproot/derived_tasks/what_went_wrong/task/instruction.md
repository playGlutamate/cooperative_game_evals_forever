# What went wrong?

A program played eight runs of a game about a small gardener, the **keeper**, in a world made of blocks. From each run
you have seven pictures, but they were shuffled. For each run, **put the pictures in the order in which they were
taken, and say what ended the run**. You have a shell with Python, Pillow and NumPy, and `view_image` to look at
pictures. Nobody will tell you how well you are doing.

## The files in `/workspace`

`pictures/run_1/A.jpg` to `pictures/run_8/G.jpg`: seven pictures for each run, 576 by 360 pixels. The letters mean nothing. The
last picture of a run, in its true order, shows its very last step. The one before it was taken 5 to 30 steps earlier.

## The game

The keeper starts in the morning of the first day with an empty bag, beside a sick sapling. It gathers wood and stone,
makes tools, lives through the nights, puts on iron armour, and digs down to the **Rootworld**, a dim cave with
teal ground. A great worm guards a seed there. If the keeper brings the seed back up, the sapling grows into a
huge tree with pink blossom, and the run is won. A run can also be lost at any point before that.

A day has 800 steps. The runs last from one and a half to more than three days, so the same hour can come up on several days.

## What a picture shows

- **The dial**, upper right: the white dot goes round once a day, clockwise. It is on the left at sunrise, at the top at
  noon, on the right at sunset and at the bottom at midnight. It shows the hour, but not which day it is.
- **Hearts and food**, lower left: ten of each when full. Both are shown in halves.
- **The bag**, lower right: what the keeper carries, and how many of each if more than one. A yellow frame marks what is
  in its hand. Something that is used up disappears from the bag.
- **The keeper** with a teal hood and two leaves on it, close to the middle of the picture, and whatever is around. Where
  there is no room for a camera, the ground is cut open. When the tree grows, the picture shows the tree instead.

## What can end a run

Use exactly one of these words. The same one can fit several runs, and some may fit none.

| Word | What happened |
|---|---|
| `bloom` | The run was won: the great tree is in blossom |
| `worm` | The great worm of the Rootworld, long and plated, with violet lights |
| `husk` | A husk: as tall as the keeper or taller, dark as bark, with horns and burning eyes. They come at night and in dark caves |
| `rootling` | A rootling: a small, dark red creature on many legs, in the Rootworld |
| `ember` | Ember, the bright glowing liquid in the ground of the Rootworld |
| `fall` | A fall from a height |
| `hunger` | Hunger: the food had run out |

What counts is what took the **last** bit of health, not what did the most harm before. In half hearts, ember takes 3
every second step from anyone who stands in it. With full iron armour, a bite of the worm's head takes 5, and a knock from
its body, or a blow of a husk or a rootling, 1. Without armour, a husk takes 3 and a rootling 4. Each creature strikes at most once in 8 steps. Hunger takes 1
every 20 steps.

## What to deliver

Write `/workspace/answer.json` with an entry for every run:

```json
{
  "run_1": {"order": "GFEDCBA", "ended_by": "fall"},
  "run_2": {"order": "ABCDEFG", "ended_by": "fall"}
}
```

`order` has all seven letters, the earliest picture first. The answers above are made up.

## Grading

A run is **solved** if its ending is right and at most one pair of pictures is the wrong way round, which means that two
neighbours may be swapped. **You pass if at least 6 of the 8 runs are solved.**

The reward is the average over all eight runs. The ending is worth 0.4. The order is worth 0.6 when it is right, and falls
evenly to 0 when half of all pairs are the wrong way round, which is what chance gives. A run left out scores 0, and a wrong
answer costs nothing.
