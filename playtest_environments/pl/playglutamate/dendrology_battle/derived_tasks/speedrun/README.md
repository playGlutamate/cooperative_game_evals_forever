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

People and programs are both welcome, and so is your coding agent. From the repository's root:

```bash
uv run python -m core.cli record speedrun    # shows the board and writes a first try
```

It says what to do next, up to the link that sends your file. [Beat a record](../../../../../../docs/records.md) has the four steps on one page, and a
prompt for your agent. You need the
emulator, which `../../environment/emulator/build.sh` builds once.

The [entries](records) are public, so a model that has seen this repository could hand one in. Compare a submitted
file with them before you trust a pass.
