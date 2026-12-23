# extract_audio

Capability: `binary_reverse_engineering`. The agent gets the ROM, Python with numpy and capstone, and an ARM
toolchain, but **no emulator, no source and no network**. It must write the first second of the game's sound to
`first_second.wav`. **Only a file with every sample right passes.**

## What "perfect" means here

Emulators turn the console's sound into 44.1 or 48 kHz in different ways, so recordings from two of them never
match. The task therefore asks for what the game itself computes: the signed 8-bit samples it puts into the
hardware's queue for recorded sound (direct sound FIFO A).

| | |
|---|---|
| Stream | the bytes put into FIFO A, before volume, resampling or filtering |
| Shape | mono, 8 bits, 32,768 Hz, 32,768 samples |
| Sample 0 | the first byte put into the queue after power-on, silent or not |
| Left out | the four tone generators, a separate piece of hardware. The game does not sound them in this second |

The stream does not depend on how fast the console runs the code, on the battle's seed or on the buttons, as long
as the game keeps the queue fed, which it does.

## Grading

The verifier parses the WAV strictly (at most 64 KiB, exactly this format) and compares it with
`task/verifier/reference.wav`. Reward is 1 or 0. The metrics tell how close a miss came:

| Metric | Meaning |
|---|---|
| `percent_equal` | samples that are exactly right |
| `first_difference` | index of the first wrong sample |
| `similarity` | 1 minus the size of the error over the size of the sound: 1 is the same, 0 no nearer than silence |

There is no `replay.json`: nothing is played.

## Where the reference comes from

1. `recording/` runs the ROM in unmodified mGBA 0.10.5 and logs every write to the sound hardware. The reference is
   that recording. `recording/compare.py` records again and fails if anything the prompt says is untrue.
2. `task/solution/render.py` gets the same 32,768 samples without running any of the ROM's code. It reads the music
   from the ROM and does the mixer's sums again.
3. A test runs the ROM in the environment's emulator and finds every stretch of the reference in the console's
   memory just after it is played.

What a recording shows, the same on arm64 and amd64:

| Claim | Found |
|---|---|
| Sound begins with silence | the first sample that is not 0 has index 1,581 |
| The queue never runs dry | at least 14 samples are left at every refill |
| Nothing else sounds | no write to FIFO B, no tone generator started or sounding |

```bash
docker build -t extract-audio-recording -f <this folder>/recording/Dockerfile .   # add --platform linux/amd64 for the other
docker run --rm --network none extract-audio-recording
uv run pytest <this folder>/tests   # step 3 needs the emulator: environment/emulator/build.sh
uv run python -m core.cli check extract_audio
```

The task is pinned to one build of the ROM by `task/rom.sha256`; neither image builds with another. After a new
ROM, record the reference again, correct the hash and the addresses in `render.py`, and raise the task version.
