# cruel_level

Capability: `open_ended_level_design`. The agent designs a level whose **shortest win is as long as possible**. Level 1
takes 21 moves. 300 passes, and nobody knows the limit.

![Two sheep, and a carrot that needs 341 moves to pen them](../../../../../../docs/media/cruel_level.gif)

*The level to beat: two sheep, 341 moves, and no shorter way. A simple search program found it, not a model.*

The verifier runs `judge.cpp`, which searches every reachable position, so the score is exact and there is no opinion in
it. It then plays the win on the real game and saves it as `replay.json`. The agent has the same judge. The metrics give
`moves` and the winning `solution`. The reference solution came from a plain hill climb.

## Beat the record

People and programs are both welcome, and so is your coding agent. From the repository's root:

```bash
uv run python -m core.cli record cruel_level    # shows the board and writes a first try
```

It says what to do next, up to the link that sends your file. [Beat a record](../../../../../../docs/records.md) has the four steps on one page, and a
prompt for your agent. To play a level, yours or the best: `uv run
python <this folder>/play.py <level.txt>`.

The [entries](records) are public, so a model that has seen this repository could hand one in. Compare a submitted
file with them before you trust a pass.
