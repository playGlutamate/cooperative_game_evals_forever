import { image } from "../../lib/assets.js";
import { chapter, stamp } from "../../lib/chapter.js";
import { out, ramp } from "../../lib/ease.js";
import { COLOR } from "../../lib/theme.js";
import { backdrop, fade, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { TASKS, screen } from "../game.js";
import { DENDROLOGY } from "../timeline.js";

const { start: START } = DENDROLOGY.SCENES.find((scene) => scene.id === "screen");
const OPEN = 1.05;
const PAINT = 1.25;
const RIGHT = 5.5 * BEAT;
const FRAME = { x: 108, y: 200, scale: 5 };
const SIDE = 1376;

export default {
  id: "screen",

  async load() {
    this.first = await image(`${TASKS}/extract_first_frame/task/verifier/first_frame.png`);
  },

  /** The first picture of the game, painted in the order in which the console draws it. */
  draw(ctx, t) {
    backdrop(ctx, START + t);
    const painted = Math.round(38400 * ramp(t, PAINT, RIGHT));
    const done = t >= RIGHT - 1e-6;
    fade(ctx, ramp(t, OPEN, OPEN + 0.25), (layer) => {
      layer.translate(0, 40 * (1 - out(ramp(t, OPEN, OPEN + 0.5))));
      this.paint(layer, painted);
    });
    say(ctx, t - OPEN, ["The game's", "first picture,", "drawn from", "the ROM"], { x: SIDE, y: 270, size: 60, align: "left", stagger: 0.04 });
    fade(ctx, ramp(t, OPEN + 0.1, OPEN + 0.35), (layer) => {
      say(layer, 9, [painted.toLocaleString("en-US")], { x: SIDE, y: 690, size: 124, align: "left", color: COLOR.hot });
      say(layer, 9, [done ? "pixels, all exact" : "pixels"], { x: SIDE, y: 764, size: 54, align: "left" });
    });
    stamp(ctx, t - RIGHT, { x: SIDE + 221, y: 900, passed: true, note: "Both models passed", scale: 0.74 });
    chapter(ctx, t, 4, "Redraw the screen without an emulator");
  },

  paint(ctx, painted) {
    const { x, y, scale } = FRAME;
    const [wide, high] = [240 * scale, 160 * scale];
    const [rows, rest] = [Math.floor(painted / 240), painted % 240];
    screen(ctx, this.first, x, y, wide);
    if (rows >= 160) return;
    ctx.fillStyle = COLOR.bubble;
    ctx.fillRect(x + rest * scale, y + rows * scale, wide - rest * scale, scale);
    ctx.fillRect(x, y + (rows + 1) * scale, wide, high - (rows + 1) * scale);
    ctx.fillStyle = COLOR.hot;
    ctx.fillRect(x, y + rows * scale, wide, scale);
  },
};
