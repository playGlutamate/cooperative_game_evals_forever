# Trailer music

The main theme and sound effects are synthesised from scratch in Python: no samples, no other people's tracks.
F minor, 128 BPM, 16 bars, exactly 30.0 seconds, following `../video/src/timeline.js`.

```bash
uv run --with numpy --with scipy python design/music/compose.py   # out/trailer.wav and out/theme.wav (music only)
uv run --with numpy --with scipy python design/music/check.py     # measure them, exit 1 on a fault
```

It needs Node to read the timeline. Both files are 48 kHz, 24-bit stereo at -14 LUFS with true peak under -1 dBTP.

| File | What it holds |
|---|---|
| `song.py` | The tune, the chords, one function per scene, and the mix levels |
| `cues.json` | When each sound effect plays |
| `sfx.py` | The sound effects |
| `drums.py`, `synth.py` | Drum voices; oscillators, filters, reverb |
| `mix.py` | Mastering and loudness |

## Moving a sound

Edit `cues.json` and run `compose.py` again. Nothing else needs to change.

```json
{"time": 20.15625, "sound": "win", "gain": 1.0}
```

`time` is seconds from the start of the film and `gain` 1 sits properly over the music. Optional: `pitch` in
semitones, `pan` from -1 (left) to 1, `duck` from 0 to 1 for how far the music drops underneath, and `length` in
seconds, which stretches `fall`, `rise` and `typing` and cuts any other sound short.

| Sound | What it is |
|---|---|
| `impact`, `slam` | A cinematic hit; the logo landing |
| `hit`, `pop` | A tight punch for a title; a bubble bursting |
| `whoosh` | Peaks **on** the cue, so it starts 0.35 s before |
| `rise` | Climbs for `length` seconds, then stops dead: put a hit there. The music ducks under it |
| `suck` | A reversed crash that ends **on** the cue and takes the music out for a moment |
| `click`, `typing`, `shutter` | One mouse click; a run of keystrokes; a camera |
| `push`, `pling` | Shoving a sheep; a sheep in the pen |
| `tick`, `heartbeat` | The move counter losing one; lub-dub, with the music pulled right back |
| `fail`, `win` | A sour stab; a triumphant chord. The music ducks under both, wherever they are |
| `fall` | A whistle that dives, then lands `length` after the cue (0.94 s by default) |

Changing the length or order of scenes in the timeline needs a new arrangement in `song.py`, which will say so.

Code and music are Apache-2.0.
