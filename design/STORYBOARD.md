# Trailer storyboard

30.0 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 16 bars. Cuts land on bars or
half bars.

**The one idea a viewer must leave with:** put up one level of your game, and agents playtest it, get challenged on it and
build on it. It is open source, for all gamers, and you can add yours today.

One level carries the whole film. Four unique challenges are set on it, and the fourth ends on a level the agent designed.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 2.5 | 0.000-4.688 | `hook` | The logo and the repository's name at the top left. "Open source playtest framework for all gamers" beside the end of Opus 5.6's four-agent win: it opens close on the pen, sheep 3 goes in at 0.47, sheep 2 at 0.70, sheep 1 at 1.41 and an agent at 1.64, while the picture pulls back. At 0.94 "Agents playtest your games". At 1.875 the game's logo and its rule: push sheep into the pen, 3, 2, 1, then the carrot walks in. At 3.75 "One level,", at 3.98 "4 unique challenges" as the board becomes four, numbered 1 to 4 |
| 3 | 4.688-10.313 | `play` | **Challenge 1: Blind playtesting with no rules.** The real Opus 5.6 run. It plans 1, 2, 3 and loses at input 17. The game stays on screen and the music plays on while the plan becomes 3, 2, 1. Solved in 41 inputs, then a line from its playtest report |
| 2.5 | 10.313-15.000 | `multiview` | **Challenge 2: 3D reconstruction.** The 2D board folds up into 3D, the agent only gets ten photos, it must rebuild the map and find the solution. Passed |
| 3 | 15.000-20.625 | `multiplayer` | **Challenge 3: Multi-agent coordination.** Haiku 5.5 against Opus 5.6, four agents each, 18 moves. Failed and Passed. "Sorry team..." has its own quiet beat |
| 2.5 | 20.625-25.313 | `holes` | **Challenge 4: Implement new game mechanic.** An agent writes the code for holes that subtract from sheep, and a sheep falls in. Passed |
| 2.5 | 25.313-30.000 | `finale` | The logo. At 26.25 "Your level": a level file becomes a board. At 27.19 "Agents playtest it": the recorded 20-move run on that board, in fast forward from 26.95, slowing for the last moves. Passed at 27.66. From 28.125 the end card: "Author an eval today" and the address |

## Taste

The hand-drawn game leads and the sheep are the stars. Failure is shown as plainly as success. No hype words, and the
word "AI" appears nowhere in the film; model names stay. A shake, ring or glow marks an event in the story, or it goes.
No confetti.

The picture is dark. All words are in one calm typeface, in sentence case, with no outline or block shadow, and they land
or rise quickly into place. Copy is plain, accurate technical writing.

## Facts the film may state

Everything shown as a model's play is replayed from a rollout in this repository. Do not invent quotes or results.

- `play_visual`: Opus 5.6 won in 41 inputs. It works from **screenshots**, not a video stream, so never say "video".
- `multi_view`: ten pictures, Opus 5.6 rebuilt the map 100% right and won.
- `multi_agent_4p`: 18 moves is the proven minimum. Opus 5.6 won on move 18. Haiku 5.5 ran out with 2 of 3 penned.
- `add_hole_mechanic`: Opus 5.6 passed, 15 of 15 features. Haiku 5.5 passed too, so do not imply that it failed.
- One attempt per model per task. The versus shot says so in small print.
- In level 1 the goal is a **pen**. Holes exist only in the fourth task.
- The level file in `finale` is the one Haiku 5.5 wrote in the fourth task, and the run is Haiku's own winning solution to it.

Quotes may be shortened with "..." but not reworded.
