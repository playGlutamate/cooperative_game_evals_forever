# draw_a_heart

Capability: `open_ended_level_design`. The agent designs a solar system and one launch, so that **the comet's trail draws
a heart**. Nothing steers the comet but gravity. At most 5 units off passes, on a heart 640 units wide.

![One comet, nine planets and no steering](../../../../../../docs/media/draw_a_heart.gif)

*The drawing to beat: 1.97 units off. A search program found it, not a model. The flight takes 18 seconds, shown faster.*

The verifier flies the comet with the game's own physics and measures the distance both ways, from the trail to the heart
and back, so neither half a heart nor a scribble across it scores well. The drawing also has to close, and no
point may be far off, because a mean alone would forgive a hole or a tail. The agent has the same program. `replay.json` shows
the drawing being made.

Why 5 units? While we looked for a solution, each search that settled on a wrong idea, such as a heart without a notch,
ended 6.5 to 17 units off. Each that found a good one ended below 4.6.

## Beat the record

People and programs are both welcome. The best drawings so far are in [`records/`](records), named by their distance.

```bash
cd playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart
uv run python measure_drawing.py my_heart.json my_heart.png
```

To enter, add one file, `records/<distance>_<your GitHub name>.json`, and open a pull request. The distance has two
decimals, such as `1.80`. The tests measure it again. The format is in the
[instruction](task/instruction.md). Say in the pull request how you made the drawing.

The records are public, so a model that has seen this repository could hand one in. Compare a submitted drawing with
`records/` before you trust a pass.
