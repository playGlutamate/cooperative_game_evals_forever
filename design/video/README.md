# Trailer video

```bash
cd design/video
npm install
node render.mjs                              # out/trailer.mp4, picture plus design/music/out/trailer.wav if present
node render.mjs --scene multiplayer          # one scene
node render.mjs --still 14.2 --out out/a.png # one frame, at a time in seconds
node render.mjs --sheet 2                    # contact sheet, 2 frames a second
```

It needs Node, ffmpeg and Google Chrome or a Playwright Chromium. Chrome runs headless and hands over canvas pixels.
Nothing captures the screen. Open `http://127.0.0.1:8123/design/video/` while `node render.mjs --serve` runs to
scrub the film by hand.

## How a scene works

Each file in `src/scenes/` exports `{ id, load(env), draw(ctx, t, env) }`. `draw` paints the 1920x1080 frame at `t`
seconds after the scene starts. It must depend only on `t`: no clocks, no `Math.random`, no state kept between
frames. That is what makes the export repeatable. A 3D scene renders to its own canvas and draws it into `ctx`.

Game art is by PlayGlutamate under CC BY-NC 4.0. Code is Apache-2.0.
