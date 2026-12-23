# cruel_level

Capability: `open_ended_level_design`. The agent designs a level whose **shortest win is as long as possible**. Level 1
takes 21 moves. 300 passes, and nobody knows the limit.

![Two sheep, and a carrot that needs 341 moves to pen them](../../../../../../docs/media/cruel_level.gif)

*The level to beat: two sheep, 341 moves, and no shorter way. A simple search program found it, not a model.*

The verifier runs `judge.cpp`, which searches every reachable position, so the score is exact and there is no opinion in
it. It then plays the win on the real game and saves it as `replay.json`. The agent has the same judge. The metrics give
`moves` and the winning `solution`. The reference solution came from a plain hill climb.

The records are public, so a model that has seen this repository could hand one in. Compare a submitted level with
`records/` before you trust a pass.

## Beat the record

People and programs are both welcome. The best levels so far are in [`records/`](records), named by their number of
moves.

```bash
cd playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level
g++ -std=c++20 -O2 -o judge task/workspace/judge.cpp
./judge my_level.txt                     # the shortest win
uv run python play.py my_level.txt       # play it in the browser
```

To enter, add one file, `records/<moves>_<your GitHub name>.txt`, and open a pull request. The moves take four digits,
such as `0300`. The tests check the number. The format and limits are in the [instruction](task/instruction.md). Say in
the pull request how you made the level.
