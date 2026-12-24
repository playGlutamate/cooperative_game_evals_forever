// The change itself, line for line, and the pull request that brought it in.
import { lerp, outBack, ramp } from "../../lib/ease.js";
import { FUN, MARK } from "../timeline.js";
import { placeholder } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, FONT, card, fade, measure, say } from "../look.js";
import { backdrop } from "../../dendrology/look.js";

const MERGED = MARK.merged - FUN.SCENES.find((scene) => scene.id === "land").start;
const TYPED = [0.3, 2.65];

export default {
  id: "land",
  hits: [[MERGED, 0.8]],

  async load() {
    this.story = await tell();
  },

  draw(ctx, t) {
    const { file, lines, number, title } = this.story.landed;
    backdrop(ctx);
    say(ctx, t + 0.05, ["The change *lands*"], { x: 72, y: 150, size: 110, align: "left" });
    const longest = Math.max(...lines.map(({ line }) => line.length)) + 2;
    const size = Math.min(54, 1700 / (longest * 0.6));
    const step = size * 1.75;
    const top = 250;
    card(ctx, 72, top, 1776, 760, () => {
      ctx.font = `700 40px "${FONT.mono}"`;
      ctx.fillStyle = COLOR.quiet;
      ctx.fillText(file, 116, top + 72);
      const start = top + 120;
      let left = Math.floor(lines.reduce((sum, { line }) => sum + line.length, 0) * ramp(t, ...TYPED));
      lines.forEach(({ sign, line }, row) => {
        if (left <= 0) return;
        const shown = line.slice(0, left);
        left -= line.length;
        const y = start + row * step;
        const color = { "+": COLOR.win, "-": COLOR.fail }[sign];
        if (color) {
          ctx.globalAlpha = 0.17;
          ctx.fillStyle = color;
          ctx.fillRect(72, y, 1776, step);
          ctx.globalAlpha = 1;
        }
        ctx.font = `700 ${size}px "${FONT.mono}"`;
        ctx.fillStyle = color ?? COLOR.quiet;
        ctx.fillText(sign, 100, y + step * 0.68);
        ctx.fillStyle = sign === "+" ? COLOR.text : COLOR.quiet;
        ctx.fillText(shown, 100 + size * 1.2, y + step * 0.68);
      });
    });
    if (t >= MERGED - 1e-6) this.merged(ctx, t - MERGED, number, title);
    if (this.story.placeholder) placeholder(ctx);
  },

  merged(ctx, s, number, title) {
    ctx.fillStyle = `rgba(9, 10, 16, ${0.72 * ramp(s, 0, 0.12)})`;
    ctx.fillRect(0, 0, 1920, 1080);
    fade(ctx, ramp(s, 0, 0.06), (layer) => {
      const land = lerp(1.35, 1, outBack(ramp(s, 0, 0.22)));
      layer.translate(960, 500);
      layer.scale(land, land);
      const width = Math.max(1000, Math.min(1700, measure(layer, title, 58) + 160));
      card(layer, -width / 2, -210, width, 420, null, { radius: 56, fill: "#12301f", edge: COLOR.win });
      say(layer, 9, ["Merged"], { x: 0, y: 26, size: 200, color: COLOR.win });
      say(layer, 9, [title], { x: 0, y: 130, size: Math.min(58, (58 * (width - 120)) / measure(layer, title, 58)) });
    });
    say(ctx, s - 0.3, [`Pull request #${number}`], { x: 960, y: 830, size: 72, color: COLOR.quiet });
  },
};
