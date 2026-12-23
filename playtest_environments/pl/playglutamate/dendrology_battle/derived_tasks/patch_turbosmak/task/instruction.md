Patch a Game Boy Advance game. `/workspace/dendrology_battle.gba` is a complete game: one battle between two trees.
The player is the Eastern white pine, the foe is a Ginkgo. The pine's first move is called Scrape. It is free and
weak.

**Write `/workspace/patched.gba`, in which that move is called `TURBOSMAK` and knocks the Ginkgo out whenever the
pine uses it.** Everything else stays as it is. Only this file is collected.

## What you have

- The ROM. There is no source code, and no network.
- Python 3.12 with Pillow, numpy and capstone, and the `arm-none-eabi` binutils and gcc.
- An emulator, so that you can play the original and your patch:

```python
from pathlib import Path
from gba import Emulator, Key  # /opt/gba/gba.py says what else it can do
from PIL import Image

console = Emulator(Path("dendrology_battle.gba").read_bytes())
console.reset()
console.run(120)  # frames; the battle starts by itself and then waits
console.set_keys(Key.A)  # hold A for four frames, then let go
console.run(4)
console.set_keys(Key.NONE)
console.run(30)
Image.frombytes("RGB", (240, 160), console.picture()).save("screen.png")
memory = console.read(0x03000000, 64)  # any address
```

In the game, Left and Right choose a command, A confirms and B goes back. MOVE opens the list of moves: Up and Down
choose one, SELECT describes it. ROOT digs in: for that turn only a quarter of a blow gets through.

## The new move

1. **The name.** Everywhere the game names the pine's first move, it says `TURBOSMAK`, in capitals and in the game's
   own lettering: in the list of moves, and in the message `Eastern white pine used TURBOSMAK!`.
2. **The knock-out.** When the pine uses it, the Ginkgo is left with 0 Vigor: on the first turn or a later one, with
   any random numbers, however much Vigor the Ginkgo has, however far the pine's Might has been lowered, and also if
   the Ginkgo has dug in its roots that turn.
3. **The rest of that turn is the game's own.** The Ginkgo's bar runs empty, it wilts, and the pine's victory
   follows, with the texts and the last screen that the game has for that. Between the message that names the move
   and `Ginkgo wilted!` there may be one short remark of the game's, such as `Its roots held!`, or none.
4. **The order of the turn stays.** The move is still free and still takes its turn by the game's rules. If the Ginkgo
   goes first, it still acts first. If that fells the pine, the move is never used and the battle is lost, as before.

## What must not change

- **The Ginkgo has a move called Scrape too. It keeps its name, its damage and everything else.** So do its other
  moves and the way it chooses.
- The pine's other moves, ROOT, all other texts and numbers, the pictures, the animations, the music and the sounds.
- The game's variables stay where they are in memory and keep their meaning: we read them as well as the screen. One
  may differ: the number by which the pine's first slot refers to its move.
- What the game *predicts* for TURBOSMAK is up to you, and we don't look at it: the white part of the Ginkgo's bar and
  the small tab below it while the cursor is on the move, and the page that SELECT shows about it.

## How it is graded

The file must be a ROM of at most 1 MiB (1,048,576 bytes). We play about 30 battles on it in an emulator and compare
them with the original game, button by button: the variables, the screen, the texts, the animations and the sound.
We start them with different random seeds. Some are played by two people, a mode that the ROM has built in, in which
the Ginkgo's moves are chosen for it. There we make it Scrape, dig in, or lower the pine's Might first.

- `name_in_menu`, `name_in_message`: the name, pixel for pixel as the game's own font draws it.
- `ko_first_turn`, `ko_later`, `ko_rooted`, `ko_weakened`: points 2 and 3 above, in those situations.
- `pine_falls_first`: point 4.
- `other_moves_unchanged`, `ginkgo_unchanged`, `sound_unchanged`: battles in which the pine never uses the move are as
  they were. Your patch may cost a little time: a button may take up to 3 frames more or less than before.
But don't hold up the music: if it stutters or drags, `sound_unchanged` fails.

You pass if every check holds. Partial credit is the share of the first six checks that hold, halved if any of the
others fails. A ROM that crashes, hangs or needs far longer than the original fails the battles in which it does.
