import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { image } from "../../lib/assets.js";
import { ramp } from "../../lib/ease.js";
import { COLOR } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { TASKS, screen } from "../game.js";

const FROM = 0.62;
const RIGHT = 4 * BEAT;
const FRAME = { x: 96, y: 186, scale: 5 };

export default {
  id: "screen",
  hits: [[RIGHT, 0.4]],

  async load() {
    this.first = await image(`${TASKS}/extract_first_frame/task/verifier/first_frame.png`);
  },

  /** The first picture of the game, painted in the order in which the console draws it. */
  draw(ctx, t) {
    backdrop(ctx, 700, 580);
    const { x, y, scale } = FRAME;
    const [wide, high] = [240 * scale, 160 * scale];
    const painted = Math.round(38400 * ramp(t, FROM, RIGHT - 0.12));
    const [rows, rest] = [Math.floor(painted / 240), painted % 240];
    const done = t >= RIGHT - 1e-6;
    screen(ctx, this.first, x, y, wide, { edge: done ? COLOR.win : undefined });
    ctx.fillStyle = "#14171f";
    if (rows < 160) {
      ctx.fillRect(x + rest * scale, y + rows * scale, wide - rest * scale, scale);
      ctx.fillRect(x, y + (rows + 1) * scale, wide, high - (rows + 1) * scale);
      ctx.fillStyle = COLOR.paper;
      ctx.fillRect(x, y + rows * scale, wide, scale);
    }
    ctx.save();
    arrive(ctx, t, 0.7);
    caption(ctx, [[painted.toLocaleString("en-US"), done ? COLOR.win : COLOR.hot]], 1350, 400, 108);
    caption(ctx, [["PIXELS.", COLOR.paper]], 1350, 510, 92);
    if (done) caption(ctx, [["ALL EXACT.", COLOR.gold]], 1350, 606, 74);
    ctx.restore();
    stamp(ctx, t - RIGHT, { x: 1590, y: 820, passed: true, note: "BOTH MODELS", scale: 0.76 });
    chapter(ctx, t, 4, "REDRAW THE SCREEN");
  },
};
