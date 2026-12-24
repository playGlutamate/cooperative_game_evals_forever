# Trailer music

The main theme and sound effects are synthesised from scratch in Python: no samples, no other people's tracks.
Late-night lofi with a two-step under it: electric piano, a round walking bass, dusty swung drums, a muted mallet
for the tune, a little console sparkle, tape and vinyl. F minor, 128 BPM, 16 bars, exactly 30.0 seconds, following
`../video/src/timeline.js`. The energy comes from the groove and from the places where it stops, not from loudness.

```bash
uv run --with numpy --with scipy python design/music/compose.py   # out/trailer.wav and out/theme.wav (music only)
uv run --with numpy --with scipy python design/music/check.py     # measure them, exit 1 on a fault
```

Add `--film dendrology` to both for the other trailer: `out/dendrology.wav` and `out/dendrology_theme.wav`. That theme
is in D minor and 25.5 bars long, for the same band. It stops once, so that the game's own first second can be heard,
which is the one sound here that is not synthesised: it comes from the ROM and is CC BY-NC 4.0.

`--film fun` makes `out/fun.wav` and `out/fun_theme.wav` for "Is it fun?", in G minor and 32 bars long. Its tune is a question of
three notes that stops half a step short of home, and gets there when the improvement is merged.

It needs Node to read the timeline. Both files are 48 kHz, 24-bit stereo at -15 LUFS with true peak under -1.5 dBTP.

| File | What it holds |
|---|---|
| `song.py` | The tune, the chords, one function per scene, and the mix levels |
| `cues.json` | When each sound effect plays |
| `dendrology.py`, `dendrology_cues.json` | The same two for the Dendrology Battle trailer |
| `fun.py`, `fun_cues.json` | The same two for the "Is it fun?" trailer |
| `films.py` | Which timeline, song and cues make a film, and where `check.py` expects its hits |
| `sfx.py` | The sound effects |
| `voices.py`, `drums.py` | The instruments: keys, mallet, bass, pad, chimes, vinyl; the kit |
| `synth.py` | Oscillators, filters, tape, reverb |
| `mix.py` | Mastering and loudness |

## Moving a sound

Edit `cues.json` and run `compose.py` again. Nothing else needs to change.

```json
{"time": 20.15625, "sound": "passed", "gain": 1.0}
```

`time` is seconds from the start of the film and `gain` 1 sits properly over the music. Optional: `pitch` in
semitones, `pan` from -1 (left) to 1, `duck` from 0 to 1 for how far the music drops underneath, and `length` in
seconds, which stretches `fall`, `rise` and `typing` and fades any other sound out there.

| Sound | What it is |
|---|---|
| `impact`, `slam` | A felt mallet on a big drum; the same under a spread of chimes, for the logo |
| `hit`, `pop` | A wooden knock for a title or caption; a small bubble |
| `whoosh` | A breath of air. It peaks **on** the cue, so it starts 0.35 s before |
| `rise` | A filter opening for `length` seconds, then nothing: put a hit there. The music dips under it |
| `first_second` | The first second of Dendrology Battle, from the ROM. Silence the band under it |
| `click`, `typing`, `shutter` | One mouse click; a run of keystrokes; an old camera |
| `push`, `pling` | A woolly shove; a sheep in the pen, two warm notes |
| `tick`, `heartbeat` | The move counter losing one; lub-dub, with the music pulled right back |
| `fail`, `passed` | A low double bonk; the chord the theme keeps promising. The music ducks under both |
| `miss` | A loss in passing: one soft low note, and the music carries on |
| `fall` | A slide whistle that dives, then a soft landing `length` after the cue (0.94 s by default) |

The full stops, such as the one after "Sorry team", belong to the music: they are `SILENCES` in `song.py`.

Changing the length or order of scenes in the timeline needs a new arrangement in `song.py`, which will say so.

Code and music are Apache-2.0.
