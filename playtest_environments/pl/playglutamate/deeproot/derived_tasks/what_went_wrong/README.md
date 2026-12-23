# what_went_wrong

Capability: `visual_event_reconstruction`. The agent gets seven shuffled pictures from each of eight recorded runs. For
each run it puts them in order and says what ended it: the worm, a husk, a rootling, ember, hunger, a fall, or a win.

`where_was_this` asks for a place in a world that is known. This task asks for time and cause. The order needs several
pictures at once: the dial gives the hour but not the day, and the bag gives progress but leaves the order open. The
ending needs a close look at the last moments, because the worm is often near when something else takes the last heart.

A run is solved if its ending is right and at most one pair of pictures is swapped. **Six of eight pass.** The reward
gives credit for each run, 0.6 for the order and 0.4 for the ending.

## Where the runs come from

All eight are real runs of this repository's own bots: six by the first hand-written bot, and two by the trained bot's
program with its fight numbers at 0, and all are in worlds that no training or test used. `render/recorded/` has every
action, and a test plays them again and compares the truth. `render/choose.py` takes seven moments of each run by what
the game says, such that the dial alone puts at least four pairs the wrong way round and only one order fits both dial
and bag.

## Can it be solved?

`task/solution/read_pictures.py` is the reference solution. It gets the agent's pictures and nothing else: it reads dial,
hearts and food by colour, finds the things in the bag as drawings that come up again and again, and takes the order
with the fewest changes. It solves **all eight runs**, in a few seconds.

It was written and adjusted on 22 other runs, made in the same way, and then tried once on these eight. On those 22 it
gets 19 orders and 18 endings right. It mixes up ember, worm and rootling when the worm covers the keeper, so eight of
eight is partly luck. No model has tried the task yet.

## Shortcuts

The tests sort the pictures by name, file size, brightness, dial, number of things in the bag, hearts and food, both
ways round. None solves more than one run, **even when all endings are given away**. Random answers average below 0.2.
The pictures carry no metadata.

## Making the files

```bash
uv run python <this folder>/render/make_task.py                # pictures and truth; needs Node and Playwright
uv run python <this folder>/render/make_task.py --no-pictures  # the truth alone
```

The pictures come from the film player in `environment/web/`, drawn by SwiftShader, Chromium's software renderer. The
files in `task/workspace/pictures/` are the ones that count. If you make them again, raise the version.

The workspace's Dockerfile lets Docker fetch Pillow and NumPy by address and checksum, and installs them without a
network. So it also builds where `pip` inside a build cannot reach PyPI. It needs BuildKit, which Docker has used by
default since version 23.
