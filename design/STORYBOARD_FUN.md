# "Is it fun?" trailer storyboard

60.0 seconds, 1920x1080, 30 fps (as the shots of the world), 128 BPM: exactly 32 bars of 1.875 s. Cuts land on bars or half bars. It is the
sibling of the [Carrot](STORYBOARD.md) and [Dendrology](STORYBOARD_DENDROLOGY.md) trailers and shares their look.

**The one idea a viewer must leave with:** one prompt gets your game playtested for fun: agents play, say how it feels, and
the game gets better.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 4 | 0.000-7.500 | `hook` | The world of Deeproot, moving, full frame. "Agents can finish your game." Then, at 3.750: "But is it *fun*?" |
| 3.5 | 7.500-14.063 | `prompt` | The first words of the prompt, typed into a coding agent, and where the full one stands. At 11.250 it is sent, and the game comes up |
| 4 | 14.063-21.563 | `play` | The real players in Deeproot. One picture, then all six from 17.813, then how many reached the goal; the others go dark |
| 4 | 21.563-29.063 | `aloud` | Taste mode: the world fills the frame and a player says what it feels. One quote, then another at 25.313 |
| 4.5 | 29.063-37.500 | `judge` | Another agent reads the whole session. From 30.938 the moments light up on a timeline, one each half bar |
| 3.5 | 37.500-44.063 | `improve` | A feedback agent proposes one change, with the names of the files |
| 3 | 44.063-49.688 | `land` | The real diff. At 47.813 the merged pull request, while the ground gets its new paint, from the same camera |
| 3 | 49.688-55.313 | `again` | The players play again, before beside after: first what Opus said of the ground, then how many of six got the stone pick |
| 2.5 | 55.313-60.000 | `end` | The logo, "Is your game fun?", the command, the address |

## Sound

`node design/video/src/fun/timeline.js` prints the same numbers, with the cues that the sound must hit.

- `hook`: air and wind, no drums before "fun" at 3.750. `prompt`: soft key clicks, a push at 11.250.
- `play`: the groove starts. `aloud`: thinner, so that one reads. `judge`: one rising note for each light.
- `improve`: a held breath. `land`: the drop at 47.813, on "Merged". `again`: the fullest part. `end`: the last chord rings out.

## Truth

- Every run, quote, number, diff and picture comes from the files of the real runs, and the film does not load if a quote is not in its
  transcript or a file is missing. Quotes may be shortened with "..." but not reworded.
- Until then a scene carries a PLACEHOLDER mark. None may be left in the published cut.
- If the second run is no better, the film says what it was and claims nothing. After the change 6 of 6 got the stone pick, before it
  4 of 6. They were not faster, and six a side can be chance, so the film shows the counts and their size, and nothing else.
- What a model says about itself is not a measure of fun. The film says so in small print where it shows the moments.
- No other game is named or imitated.
