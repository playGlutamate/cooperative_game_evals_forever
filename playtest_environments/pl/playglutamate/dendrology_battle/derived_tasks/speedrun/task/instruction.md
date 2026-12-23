# Speedrun a Game Boy Advance battle

`/workspace/dendrology_battle.gba` is a complete game: one battle between two trees. The player is the Eastern white
pine, the foe is a Ginkgo. **Win it in as few frames as you can.** The console shows about 60 frames a second. You need
**1300 frames or fewer**, less than 22 seconds from switching the console on, and every frame below that raises your score.

You don't play live. You write down which buttons are held in every frame, as in a tool-assisted speedrun, and may try
as often as you like. The same buttons always give the same battle, so a run that works for you works for us.

## What you have

- `clock.py` times a run exactly as we do. Its source shows when the clock stops: at the first frame after which the
  battle is over.
- The ROM. There is no source code, and no network.
- Python 3.12 with Pillow, numpy and capstone. You have one processor and one hour. A command is stopped after two
  minutes unless you ask for more, up to ten, so run longer work in the background.
- An emulator that can save the whole console and go back to it:

```python
from pathlib import Path
from gba import Emulator, Key  # /opt/gba/gba.py says what else it can do
from PIL import Image

console = Emulator(Path("dendrology_battle.gba").read_bytes())
console.reset()  # power on
console.run(120, draw=False)  # frames. Without drawing it is much faster
saved = console.save_state()
console.set_keys(Key.A)
console.run(4)
Image.frombytes("RGB", (240, 160), console.picture()).save("screen.png")
memory = console.read(0x02000000, 64)  # any address
console.load_state(saved)  # does not change the buttons held
```

In the game, Left and Right choose a command, A confirms and B goes back. MOVE opens the list of moves, and SELECT
describes the one under the cursor. ROOT digs in for a turn. Holding A or B hurries what is playing.

## What to deliver

`/workspace/run.txt`: one line for each stretch of frames, first the number of frames and then the buttons held during
them, joined with `+`. The first line begins at power-on.

```
100 -
2 A
1 -
2 A
30 B
```

The buttons are `A`, `B`, `SELECT`, `START`, `RIGHT`, `LEFT`, `UP`, `DOWN`, `R` and `L`, and `-` means none. Lines that
start with `#` are comments. The file has at most 65536 bytes and the run at most 20000 frames.

```
$ python clock.py run.txt
{"outcome": "not over", "frames": 135, "seconds": 2.26}
```

## Grading

You pass if the pine wins in 1300 frames or fewer. The score is 1000 divided by the number of frames, and at most 1. A
battle that is lost or not over scores nothing. Only the file that is there when you finish counts, so save your best
run as you go.
