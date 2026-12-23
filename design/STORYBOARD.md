# Trailer storyboard

30.0 seconds, 1920x1080, 60 fps, 128 BPM. One bar is 1.875 s, so the film is exactly 16 bars. Cuts land on bars.

**The one idea a viewer must leave with:** put up one level of your game and AI agents play it, get tested by it and
build on it. It is open source, and you can add yours today.

| Bars | Time | Scene | On screen |
|---|---|---|---|
| 1-2 | 0.000-3.750 | `hook` | "AI AGENTS ARE PLAYING VIDEO GAMES". Then the rule: push the sheep into the pen, 3, 2, 1 |
| 3-4 | 3.750-7.500 | `play` | **1 PLAY IT.** The real Opus 5.6 `play_visual` run: screenshots in, mouse clicks out, won in 41 clicks |
| 5-7 | 7.500-13.125 | `multiview` | **2 SEE IT IN 3D.** The 2D board folds up into 3D, ten cameras fly round it, the map is rebuilt |
| 8-11 | 13.125-20.625 | `multiplayer` | **3 TEAM UP.** Haiku 5.5 against Opus 5.6, four agents each, real messages, 18 moves ticking to 0 |
| 12-13 | 20.625-24.375 | `holes` | **4 CHANGE THE GAME.** An agent adds holes to the code, a sheep falls in, 15 of 15 features work |
| 14-16 | 24.375-30.000 | `finale` | Logo slam. "AUTHOR AN EVAL TODAY." github.com/playGlutamate/cooperative_game_evals_forever |

## Facts the film may state

Everything shown as a model's play is replayed from a rollout in this repository. Do not invent quotes or results.

- `play_visual`: Opus 5.6 won in 41 clicks. It works from **screenshots**, not a video stream, so never say "video".
- `multi_view`: ten pictures, Opus 5.6 rebuilt the map 100% right and won.
- `multi_agent_4p`: 18 moves is the proven minimum. Opus 5.6 won on move 18. Haiku 5.5 ran out with 2 of 3 penned.
- `add_hole_mechanic`: Opus 5.6 passed, 15 of 15 features. Haiku 5.5 passed too, so do not imply that it failed.
- One attempt per model per task. The versus shot says so in small print.
- In level 1 the goal is a **pen**. Holes exist only in the fourth task.

Quotes may be shortened with "..." but not reworded.
