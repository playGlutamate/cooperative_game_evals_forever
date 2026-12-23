# Trailer video

```bash
cd design/video
npm install
node render.mjs                              # out/trailer.mp4, picture plus design/music/out/trailer.wav if present
node render.mjs --scene multiplayer          # one scene
node render.mjs --still 14.2 --out out/a.png # one frame, at a time in seconds
node render.mjs --sheet 2                    # contact sheet, 2 frames a second
node render.mjs --logo                       # out/logo.png, the logo on a transparent background
```

`--film <name>` picks one of the films in `src/films.js`. The Carrot Count Sheep trailer is the default.

Six browsers draw the frames side by side (`--workers` changes that) and one encoder joins them in order, so the
full film takes well under a minute. `--raw` leaves out the finishing pass described below. Audio is added once, over
the whole film.

It needs Node, ffmpeg and Google Chrome or a Playwright Chromium. Chrome runs headless and hands over canvas pixels.
Nothing captures the screen. Open `http://127.0.0.1:8123/design/video/` while `node render.mjs --serve` runs to
scrub the film by hand.

## How a scene works

Each file in `src/scenes/` exports `{ id, load(env), draw(ctx, t, env) }`. `draw` paints the 1920x1080 frame at `t`
seconds after the scene starts. It must depend only on `t`: no clocks, no `Math.random`, no state kept between
frames. That is what makes the export repeatable. A 3D scene renders to its own canvas and draws it into `ctx`.

`src/lib/logo.js` draws the logo (`drawLogo`). `src/lib/actors.js` draws the
carrots and sheep with squash, tilt and shadows, and gives smooth positions between the states of a replay.

## Finishing

`src/lib/post.js` runs over every finished frame: a soft bloom, a short whip or punch across each cut, vignette and
grain. Nothing moves on the beat by itself. A scene marks an event in the story with one optional export, in seconds
from its own start: `hits: [[0.94, 0.8]]` is a shake and glow at 0.94 s with power 0.8. A cut has power 0.6.

`src/lib/chapter.js` holds what the four challenges share: the "CHALLENGE 1" title, the PASSED / FAILED stamp and the pen's outline.

Game art is by PlayGlutamate under CC BY-NC 4.0. Code is Apache-2.0.
