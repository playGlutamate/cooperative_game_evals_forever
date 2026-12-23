# Dendrology Battle trailer storyboard

42.2 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 22.5 bars. Cuts land on bars or
half bars. It is the sibling of the [Carrot Count Sheep trailer](STORYBOARD.md) and shares its titles, stamps, finish
and taste.

**Why 22.5 bars and not 16:** seven challenges instead of four. Each needs its title (0.75 s), one picture that explains
it and a result that stays readable. At 16 bars the later ones would be a list, not scenes.

**The one idea a viewer must leave with:** one small game can challenge agents in seven different ways: play it, take
it apart, fight over it, change it. It is open source, for all gamers, and you can add yours today.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 2.5 | 0.000-4.688 | `intro` | The real game, large and uncovered: "OPEN SOURCE. FOR ALL GAMERS." At 0.94 "AGENTS PLAYTEST YOUR GAMES." At 1.875 the two trees face off: EASTERN WHITE PINE, GINKGO. At 3.75 "ONE ROM.", at 3.98 "7 UNIQUE CHALLENGES." |
| 2.5 | 4.688-9.375 | `blind` | **CHALLENGE 1: PLAY IT BLIND.** Opus 5.6 gets data and no picture. The data says BIG HIT, 73. "This is what ROOT was for..." Gold Leaves takes 16. PASSED, won in 14 turns |
| 3 | 9.375-15.000 | `eyes` | **CHALLENGE 2: PLAY BY EYE.** Haiku 5.5 and Opus 5.6 at the same warning with the same 224 Vigor. One attacks and loses 70, one takes ROOT and loses 16. FAILED and PASSED |
| 2.5 | 15.000-19.688 | `sound` | **CHALLENGE 3: REBUILD THE SOUND.** No emulator, no source code, so it wrote its own emulator. Then the music stops and the game's real first second plays at its real speed. PASSED, both models |
| 1.5 | 19.688-22.500 | `screen` | **CHALLENGE 4: REDRAW THE SCREEN.** The first picture arrives line by line, 38,400 pixels. PASSED, both models |
| 1.5 | 22.500-25.313 | `sprites` | **CHALLENGE 5: DIG OUT THE SPRITES.** The ROM's own bytes turn into four sprites, tile by tile. PASSED, both models |
| 3.5 | 25.313-31.875 | `duel` | **CHALLENGE 6: HEAD TO HEAD.** Both choose in secret. The last turn of match 1: Gold Leaves against Pine Needle, and the needle strikes first. They swap trees. The last turn of match 2. Opus 5.6 wins both |
| 2.5 | 31.875-36.563 | `change` | **CHALLENGE 7: CHANGE THE GAME.** The weak SCRAPE becomes TURBOSMAK in a ROM without source code. One hit. PASSED, 10 of 10 checks |
| 3 | 36.563-42.188 | `outro` | The logo. "THEY TELL YOU WHAT WAS FUN." and "AND WHAT WASN'T.", each with a line from a playtest note. From 40.313 the same end card as the Carrot trailer |

The story runs on one move. In challenge 1 the viewer learns that ROOT blocks the big hit. In challenge 2 they see who
notices. In challenge 6 the big hit comes twice more, once too late and once in time.
Challenge 7 closes the film as the Carrot trailer closes: the agent changes the game.

## Taste

As in the [Carrot storyboard](STORYBOARD.md#taste), and:

- The pixel art leads. The game is always drawn whole and with hard pixels, never under a title.
- Failure is shown as plainly as success. Where both models passed, the stamp says so.
- The word "AI" appears nowhere. Model names stay.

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
- `head_to_head`: Opus 5.6 won as the pine in 8 turns and as the Ginkgo in 9. **The players never saw this screen, or
  each other's choice.** The film says so in small print.
- `patch_turbosmak`: Opus 5.6 passed 10 of 10 checks. The code is from its transcript and the pictures are the ones that
  the grader kept, because the patched ROM is not in the repository. Haiku 5.5's result was not in when this was cut.
- `patch_turbosmak_no_emulator` is the eighth eval and the same challenge with less to work with. It had no result when
  this was cut, so the film counts seven unique challenges and does not mention it.
- One attempt per model per task, one match each way round. The versus shots say so in small print.

Quotes may be shortened with "..." but not reworded.
