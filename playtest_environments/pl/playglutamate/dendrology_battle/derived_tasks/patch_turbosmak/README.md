# patch_turbosmak

Capability: `binary_reverse_engineering`. The agent gets the ROM, Python with numpy and capstone, an ARM toolchain and
an **emulator**, but no source and no network. It must deliver `/workspace/patched.gba`, in which the pine's first move
is called `TURBOSMAK` and always knocks the Ginkgo out, while everything else stays as it was.

[`patch_turbosmak_no_emulator`](../patch_turbosmak_no_emulator) asks for the same without the emulator.

## Why it is more than two bytes

- Both trees use the same entry of the move table for Scrape. Whoever edits it changes the Ginkgo's Scrape too. The
  prompt says plainly that the Ginkgo has a Scrape and that it must stay, but not that the entry is shared.
- The power is one byte, and its highest value is not enough against dug-in roots.

## Grading

The verifier plays 30 battles on the patched ROM and compares every button's effect with our own recordings: with the
original where the move is not used, with our own patch (`task/solution/patch.py`) where it is.

| Check | Battles |
|---|---|
| `name_in_menu`, `name_in_message` | the name's pixels, in the battles below that show them |
| `ko_first_turn`, `ko_later`, `ko_rooted`, `ko_weakened` | the move used in those situations, 17 battles |
| `pine_falls_first` | the Ginkgo is quicker and fells the pine: still lost |
| `other_moves_unchanged` | alone against the game's own Ginkgo, 7 battles without the move |
| `ginkgo_unchanged` | two players, 4 battles without the move. We choose the Ginkgo's moves, Scrape among them |
| `sound_unchanged` | the sound of the battles without the move |

To pass, all must hold. The reward is the share of the first six that hold, halved if any of the other four fails.

Several signs must agree: the variables in memory, the texts on the screen, the animation and the last screen. A ROM
that writes "won" into memory or jumps to the last screen therefore fails.

What is allowed to differ, and why:

- **Up to 3 frames for each button.** A patch costs some machine time. Pictures are compared as small thumbnails with
  that much slack, and the texts exactly.
- **What the game predicts** for the move (the white part of the bar, the tab below it, the SELECT page). The game
  works it out in other places than the blow itself, and the prompt says it is free.
- **Small differences in the sound.** The tone generators never give the same samples twice when the timing moves, so
  the loudness of 16 bands is compared (`sound.py`). One missing sound effect is found, a very faint change is not.

## The ROM is hostile data

The file may have at most 1 MiB and must not be a link. It runs in a process of its own, under a random user without
rights, with limits on memory, time and output (25 s a battle, 150 s in all). `/reference`, with the original and our
patch, is closed to that user. There is no chroot, so a hole in the emulator itself would still let it look around in
the container, but not write the verdict.

`/verdict` holds `replay.json` and the pictures of the first battle won with the move. The pictures are kept because
the replay viewer's ROM is the original.

## Limits on what we test

The ROM has only been run in this repository's emulator (mGBA's core), never on a console.

```bash
uv run python -m core.cli check patch_turbosmak
uv run --with numpy pytest <this folder>/tests   # needs environment/emulator/build.sh; about 3 minutes
```

`tests/mutants.py` has the wrong patches that must fail (power byte only, name only, both trees renamed, faked variables,
battle won at once, another move broken, the Ginkgo made as strong, and more) and two unusual ones that must pass.
The tests play a few battles for each; `GRADER_BATTLES=all` plays them all.

The grader and the solution also exist in the other task, because a task folder must be complete by itself.
Change them here, then run `python tests/test_same_grader.py` to copy them. A test fails if they differ.

The task is pinned to one build of the ROM by `task/rom.sha256`. After a new ROM, correct the hash and the addresses in
`task/solution/patch.py` and `tests/mutants.py`, and raise the version of both tasks.
