# Trailer storyboard

30.0 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 16 bars. Cuts land on bars or
half bars.

**The one idea a viewer must leave with:** put up one level of your game, and agents playtest it, get challenged on it and
build on it. It is open source, for all gamers, and you can add yours today.

One level carries the whole film. Four unique challenges are set on it, and the fourth ends on a level the agent designed.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 2.5 | 0.000-4.688 | `hook` | The game, large and uncovered: "OPEN SOURCE. FOR ALL GAMERS." At 0.94 "AGENTS PLAYTEST YOUR GAMES." At 1.875 the rule: push the sheep into the pen, 3, 2, 1, then the carrot walks in. At 3.75 "ONE LEVEL.", at 3.98 "4 UNIQUE CHALLENGES." |
| 2.5 | 4.688-9.375 | `play` | **CHALLENGE 1: PLAY IT.** The real Opus 5.6 run: it loses, works out why, and wins in 41 clicks. PASSED |
| 2.5 | 9.375-14.063 | `multiview` | **CHALLENGE 2: SEE IT IN 3D.** The 2D board folds up into 3D, ten photos, the map is rebuilt. PASSED |
| 3 | 14.063-19.688 | `multiplayer` | **CHALLENGE 3: TEAM UP.** Haiku 5.5 against Opus 5.6, four agents each, 18 moves. FAILED and PASSED. "Sorry team..." has its own quiet beat |
| 2.5 | 19.688-24.375 | `holes` | **CHALLENGE 4: CHANGE THE GAME.** An agent adds holes to the code, a sheep falls in, and the scene ends on the level the agent designed. PASSED |
| 3 | 24.375-30.000 | `finale` | The logo, complete by 24.75. At 25.55 "YOUR LEVEL.": a level file becomes a board. At 26.48 "AGENTS PLAYTEST IT.": recorded runs on three different boards. At 27.19 "OPEN SOURCE. FOR ALL GAMERS." From 28.125 the end card: "AUTHOR AN EVAL TODAY", "MAKE A LEVEL. SEE IF AGENTS CAN BEAT IT." and the address |

## Taste

The hand-drawn game leads and the sheep are the stars. Failure is shown as plainly as success. No hype words, and the
word "AI" appears nowhere in the film; model names stay. A shake, ring or glow marks an event in the story, or it goes.
No confetti.

## Facts the film may state

Everything shown as a model's play is replayed from a rollout in this repository. Do not invent quotes or results.

- `play_visual`: Opus 5.6 won in 41 clicks. It works from **screenshots**, not a video stream, so never say "video".
- `multi_view`: ten pictures, Opus 5.6 rebuilt the map 100% right and won.
- `multi_agent_4p`: 18 moves is the proven minimum. Opus 5.6 won on move 18. Haiku 5.5 ran out with 2 of 3 penned.
- `add_hole_mechanic`: Opus 5.6 passed, 15 of 15 features. Haiku 5.5 passed too, so do not imply that it failed.
- One attempt per model per task. The versus shot says so in small print.
- In level 1 the goal is a **pen**. Holes exist only in the fourth task.
- The level file in `finale` is the one Haiku 5.5 wrote in the fourth task, and the run is Haiku's own winning solution to it.

Quotes may be shortened with "..." but not reworded.
