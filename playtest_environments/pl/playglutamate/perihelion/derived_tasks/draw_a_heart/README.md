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

People and programs are both welcome, and so is your coding agent. From the repository's root:

```bash
uv run python -m core.cli record draw_a_heart    # shows the board and writes a first try
```

It says what to do next, up to the link that sends your file. [Beat a record](../../../../../../docs/records.md) has the four steps on one page, and a
prompt for your agent. To see a drawing:
`uv run python <this folder>/measure_drawing.py <heart.json> heart.local.png`.

The [entries](records) are public, so a model that has seen this repository could hand one in. Compare a submitted
file with them before you trust a pass.
