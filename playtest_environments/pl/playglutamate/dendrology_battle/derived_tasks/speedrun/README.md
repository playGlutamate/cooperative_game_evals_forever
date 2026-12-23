# speedrun

Capability: `tool_assisted_speedrunning`. The agent wins the Dendrology Battle in **as few frames as possible**, by
writing down which buttons are held in every frame. 1300 frames pass, and nobody knows the limit.

![The battle won in 1169 frames, 19.6 seconds after switching the console on](../../../../../../docs/media/speedrun.gif)

*The run to beat, at full speed: 1169 frames. A search over the choices of each turn found it, not a model.*

The verifier switches on its own console, holds the submitted buttons and stops the clock at the first frame after which
the battle is over. The same buttons always give the same battle. `replay.json` shows the run, one picture every third
of a second for the first 40 seconds.

The agent has the ROM, the same clock and an emulator that can save and go back. It is not told how the moves work.

## Beat the record

People and programs are both welcome. The best runs so far are in [`records/`](records), named by their frames. You
need the emulator, which `../../environment/emulator/build.sh` builds once.

```bash
cd playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun
uv run python time_run.py my_run.txt
```

To enter, add one file, `records/<frames>_<your GitHub name>.txt`, and open a pull request. The frames take four digits,
such as `0998`. The tests time it again. The format is in the [instruction](task/instruction.md). Say in the pull
request how you made the run.

The records are public, so a model that has seen this repository could hand one in. Compare a submitted run with
`records/` before you trust a pass.
