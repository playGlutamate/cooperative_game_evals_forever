# Measure a film

`playtester watch` measures a trailer, a short, or a recording of your game. It uses no model and costs nothing.

You need [ffmpeg](https://ffmpeg.org/download.html), which brings `ffprobe` too.

```bash
playtester watch film.mp4
playtester watch film.mp4 --sheets sheets          # contact sheets: numbered pictures with their times
playtester watch film.mp4 --json                   # for a program. --out facts.json writes the same into a file
playtester watch film.mp4 --covered buttons=0.85,0.4,0.15,0.4 --covered caption=0,0.8,0.85,0.2
```

`--covered` names a part of the picture that something will lie on top of, such as the buttons of the app that shows the film. The four
numbers are left, top, width and height, as shares of the picture from 0 to 1. The numbers above are only an example: measure the app that
you mean. Areas with the same name count as one.

**None of this is a measure of fun.** It finds facts that you may not have meant: a second of nothing at the start, a peak that distorts, a
loop that jumps. Whether they matter is for you to decide, or for [viewers](is-the-film-fun.md).

## What it measures

All times are seconds from the start, and shares go from 0 to 1. What could not be measured is `null`.

| In the JSON | What it is | What it does not tell you |
|---|---|---|
| `file`, `video` | Name, bytes and SHA-256. Width, height, seconds, pictures a second, how many pictures, codec | Whether a platform takes the file |
| `motion.first_movement_at` | When at least 0.05% of the picture first differs from the first picture. In 1080 x 1920 that is a patch of 32 x 32 | Whether the movement catches the eye. A fade or a new caption counts too |
| `motion.first_big_movement_at` | The same, for 5% of the picture | The same |
| `motion.still`, `share_still` | Where nothing moves for half a second or longer. A slow drift adds up, so it does not count as still | Whether standing still is wrong. A pause before a joke is still too |
| `motion.mean` | The mean share of the picture that changes from one picture to the next | What moves. A camera over an empty field moves more than a face that cries |
| `timeline` | For each half second: movement, brightness, colourfulness and the mean colour | Whether it is pleasant, or whether anything can be read |
| `cuts` | When one picture is suddenly another, and how strongly. A flash is no cut | Whether the cut works. Cross-fades, cuts between pictures with much the same outlines, and cuts right beside fast movement are missed. A very fast swing of the camera can be taken for one |
| `loop.changes`, `ratio` | How much of the picture changes from the last picture to the first, and how many usual steps of this film that is. About 1 or less cannot be told from ordinary movement | Whether the movement goes on in the same direction, or whether the story comes round |
| `loop.level_change_db` | How much louder the first tenth of a second is than the last | Whether the music goes on in time |
| `sound.integrated_lufs`, `loudness_range_lu` | Loudness as in EBU R 128 | Whether the mix is good. A voice under loud music can measure like a clear one |
| `sound.true_peak_dbtp` | The highest peak. Above 0 it distorts. Encoding to AAC can raise it | |
| `sound.silences`, `share_silent` | Where every band stays below -50 dB for 0.3 seconds or longer | Whether the silence is meant |
| `sound.onsets` | When a sound begins, or a low, middle or high band gets 6 dB louder at once | Which are effects: beats of the music are among them. A quiet sound under loud music is missed |
| `sound.on_movement`, `by_chance` | The share of these moments with movement that starts, stops or jumps within a tenth of a second, and the share that sounds at random moments would reach | Whether the sound belongs to what is seen. In a film full of movement every sound lands on some, and under music with a beat the two numbers are often about the same |
| `covered` | For each area, its share of the picture, of all that moves, and of all edges (outlines, letters, texture) | What is covered. It does not look for faces or words: look at the contact sheets |
| `sheets` | The files of the contact sheets, and the number and time of every picture on them | |

It looks at copies whose longer side is 256 points, 30 times a second at most. So it misses what is smaller than about 8 points of a 1920
points high film, and in a film with 60 pictures a second it sees every other one. Two points differ if red, green or blue differs by more
than 12 of 255.

These limits are our own choice, and not tuned to what viewers notice. We tried them on films that the tests make, where the answer is known.
For the cuts we also looked at ten short films by eye, and chose the limits so that they are right there: 18 cuts found, and light that
goes on, a camera that moves and huge things that jump left out. Three changes of shot that stay in the same place are missed. In an eleventh film, which we did not use to choose them, nothing was marked
wrongly, but only 9 of 20 changes of shot were found. Most of the others stayed in the same place and looked much alike. One was a plain cut with a
camera that moved fast right after it. So trust a cut that is listed more than a cut that is not.

## From Python

```python
from pathlib import Path

from playtester.films.measure import measure
from playtester.films.picture import Box

facts = measure(Path("film.mp4"), covered=[Box("buttons", 0.85, 0.4, 0.15, 0.4)], sheets=Path("sheets"))
print(facts.motion.first_movement_at, facts.loop.ratio)
```

`facts.to_json()` is what `--json` prints. Its `schema` is `playtester-film/1`: fields keep their names and meaning, and new ones can appear.
`does_not_tell` in it repeats the last column of the table, so that the warning travels with the numbers.
