# Trailer storyboard

30.0 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 16 bars. Cuts land on bars or
half bars.

**The one idea a viewer must leave with:** these are tests for AI, made out of games. Put up one level of your game and
AI agents get tested on it. It is open source, and you can add yours today.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 2.5 | 0.000-4.688 | `hook` | "AI AGENTS ARE PLAYING VIDEO GAMES". The rule: push the sheep into the pen, 3, 2, 1, then walk in. "4 TESTS. CAN AI PASS?" |
| 2.5 | 4.688-9.375 | `play` | **TEST 1: PLAY IT.** The real Opus 5.6 run: it loses, works out why, and wins in 41 clicks. PASSED |
| 2.5 | 9.375-14.063 | `multiview` | **TEST 2: SEE IT IN 3D.** The 2D board folds up into 3D, ten photos, the map is rebuilt. PASSED |
| 3 | 14.063-19.688 | `multiplayer` | **TEST 3: TEAM UP.** Haiku 5.5 against Opus 5.6, four agents each, 18 moves. FAILED and PASSED |
| 2.5 | 19.688-24.375 | `holes` | **TEST 4: CHANGE THE GAME.** An agent adds holes to the code and a sheep falls in. PASSED |
| 3 | 24.375-30.000 | `finale` | Logo slam. A level file becomes a board and agents play it. "AUTHOR AN EVAL TODAY" and the address |

## Facts the film may state

Everything shown as a model's play is replayed from a rollout in this repository. Do not invent quotes or results.

- `play_visual`: Opus 5.6 won in 41 clicks. It works from **screenshots**, not a video stream, so never say "video".
- `multi_view`: ten pictures, Opus 5.6 rebuilt the map 100% right and won.
- `multi_agent_4p`: 18 moves is the proven minimum. Opus 5.6 won on move 18. Haiku 5.5 ran out with 2 of 3 penned.
- `add_hole_mechanic`: Opus 5.6 passed, 15 of 15 features. Haiku 5.5 passed too, so do not imply that it failed.
- One attempt per model per task. The versus shot says so in small print.
- In level 1 the goal is a **pen**. Holes exist only in the fourth task.

Quotes may be shortened with "..." but not reworded.
