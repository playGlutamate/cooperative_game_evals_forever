# Dendrology Battle trailer storyboard

Third cut. 47.8 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 25.5 bars. Cuts land on
bars or half bars. It is the sibling of the [Carrot Count Sheep trailer](STORYBOARD.md) and shares its look.

**The one idea a viewer must leave with:** one original Game Boy Advance ROM challenges agents in seven and more
different ways. The evals are open source, and you can add yours today.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 3.5 | 0.000-6.563 | `intro` | The repository's logo and name, and **Dendrology** in the game's own lettering, over the running game. "Open source evals, made from real games". Then what it is: "An original GBA ROM", the file, "Turn-based battles", the two trees. From 4.688 "7+ unique challenges for agents" |
| 3 | 6.563-12.188 | `blind` | **1: Blind playtesting from data alone.** Opus 5.6 gets data and no picture. BIG HIT, 73. "This is what ROOT was for..." It loses 16. Won in 14 turns |
| 3 | 12.188-17.813 | `eyes` | **2: Playtesting from screenshots.** Haiku 5.5 and Opus 5.6 at the same warning with the same 224 Vigor. One attacks and loses 70, one takes ROOT and loses 16. Lost in 9 turns, won in 13 |
| 3 | 17.813-23.438 | `sound` | **3: Reconstruct game audio without an emulator.** Both models wrote their own. Then the game's real first second plays at its real speed. 32,768 samples, all exact |
| 2 | 23.438-27.188 | `screen` | **4: Redraw the screen without an emulator.** The first picture arrives line by line. 38,400 pixels, all exact |
| 2 | 27.188-30.938 | `sprites` | **5: Extract game sprites without an emulator.** The ROM's own bytes turn into four sprites. 4 of 4 exact |
| 3.5 | 30.938-37.500 | `duel` | **6: Head-to-head battles.** Both choose in secret. The last turn of match 1, they swap trees, the last turn of match 2. Opus 5.6 wins both |
| 3 | 37.500-43.125 | `change` | **7: Patch the ROM directly with a new move.** Scrape becomes TURBOSMAK, and the patched game plays on as before: the menu, the message, the win. Both models passed 10 of 10 checks |
| 2.5 | 43.125-47.813 | `outro` | What agents give back: a line on what was fun and a line on what was confusing, from their playtest notes. Then the end card with the logo, "Author an eval today" and the address |

## Taste

This is the owner's feedback on both trailers. It wins over anything older in this repository.

- **Calm and bright.** The white-to-sky `backdrop`, black sentence-case type, one orange accent. Words rise in with
  `say`. Pictures sit on floating cards. Results are soft pills. No all capitals, outlines, glows, shakes, slams or dark
  scenes.
- **Say plainly what each challenge is.** A title names the task as an engineer would. No slogans and no hype.
- **The main thing is that it works.** For the patch, show the changed game running. Never write "one hit".
- The pixel art leads. The game is drawn whole, with hard pixels, and type never covers it.
- Failure is shown as plainly as success. Where both models passed, say "both models".
- Every line stays readable: about 0.3 s a word after it has settled, and at most two things to read at once.
- The word "AI" appears nowhere. Model names stay.
- The music keeps playing while an agent plays. It stops only for the game's own second.

## Building a scene

`video/src/lib/type.js` has `backdrop`, `say`, `card`, `quote` and `fade`. `video/src/lib/chapter.js` has `chapter`, which
docks at the top left by 1.2 s (bring the picture in from 0.95 s and keep it below y = 180), and `stamp`, the result
pill. `video/src/dendrology/game.js` has `run`, `pace`, `rush`, `screen`, `lettering`, `sprite` and `check`. Do not use
`caption`, `player` or `slab`: they are the old look. Keep content inside 96 pixels of the edges.

## Facts the film may state

Everything shown as a model's play is the rollout, pressed again in the environment's emulator by
[`record.py`](video/src/dendrology/record.py), which stops if any state differs from the recording. It is shown
faster than the console plays it. Do not invent quotes or results.

- `play_with_state`: Opus 5.6 won in 14 turns with 49 presses, 59 of 265 Vigor left. It never saw a picture: the film
  shows the screen beside the data and says so. Haiku 5.5 lost in 10 turns.
- `play_from_images`: Opus 5.6 won in 13 turns. Haiku 5.5 lost in 9, with 32 of the foe's 240 Vigor left. After two
  turns both stood at 224 Vigor with Gold Leaves announced. Opus took ROOT (224 to 208), Haiku took Pine Sap (224 to 154).
  They saw still **screenshots**, so never say "video".
- `extract_audio`, `extract_first_frame`, `extract_sprites`: **both models passed all three.** Never imply otherwise.
  For the sound and the first picture both wrote a Game Boy Advance emulator in Python; for the sprites neither did.
  The code on screen in `sound` is Opus 5.6's, from its transcript.
- The submitted files are not in the repository. The grader found every sample and pixel equal to its references, so
  the film shows and plays the references.
- **The repository is open source, the game is not.** The code is Apache-2.0. The ROM, its art and its music are
  CC BY-NC 4.0 and its source is private. So say "open source" of the evals, never of the game.
- "Without an emulator" means that none was supplied. For the sound and the first picture both models wrote their own,
  and the film says so. For the sprites neither needed one.
- `head_to_head`: Opus 5.6 won as the pine in 8 turns and as the Ginkgo in 9. **The players never saw this screen, or
  each other's choice.** The film says so in small print.
- `patch_turbosmak`: Opus 5.6 passed 10 of 10 checks. Haiku 5.5 did too. The film shows Opus 5.6's: the code
  is from its transcript and the pictures are the ones that the grader kept, because the patched ROM is not in the
  repository.
- `patch_turbosmak_no_emulator` is the eighth eval and the same challenge with less to work with. Haiku 5.5
  passed it with an emulator of its own; Opus 5.6 had no result when this was cut. The film says "7+" and shows seven.
- One attempt per model per task, one match each way round. The versus shots say so in small print.

Quotes may be shortened with "..." but not reworded.
