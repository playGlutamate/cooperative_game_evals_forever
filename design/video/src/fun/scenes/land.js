// The change itself, line for line, and the pull request that brought it in.
import { inOut, lerp, outBack, ramp } from "../../lib/ease.js";
import { FUN, MARK } from "../timeline.js";
import { footage, placeholder, shade } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, FONT, card, fade, measure, say } from "../look.js";

const MERGED = MARK.merged - FUN.SCENES.find((scene) => scene.id === "land").start;
const TYPED = [0.3, 2.65];
const LONG = 52; // Characters in a row of code that a phone can still show.

/** A line of code in rows, broken between words. */
function broken(line) {
  const rows = [""];
  for (const word of line.split(" ")) {
    const longer = rows.at(-1) ? `${rows.at(-1)} ${word}` : word;
    if (longer.length > LONG) rows.push(word);
    else rows[rows.length - 1] = longer;
  }
  return rows;
}

export default {
  id: "land",
  hits: [[MERGED, 0.8]],

  async load() {
    this.story = await tell();
    [this.old, this.fresh] = await Promise.all(["ground_old", "ground_new"].map(footage));
  },
  need(t) {
    return Promise.all([this.old.need(t), t >= MERGED - 1e-6 && this.fresh.need(t)]);
  },

  draw(ctx, t) {
    const { file, lines, number, title } = this.story.landed;
    if (t >= MERGED - 1e-6) {
      this.repaint(ctx, t);
      this.merged(ctx, t - MERGED, number, title);
      if (this.story.landed.placeholder) placeholder(ctx);
      return;
    }
    this.old.draw(ctx, t, { dim: 0.62 });
    say(ctx, t + 0.05, ["The change *lands*"], { x: 72, y: 150, size: 110, align: "left" });
    const rows = lines.flatMap(({ sign, line }) => broken(line).map((part, i) => ({ sign, part, first: i === 0 })));
    const size = 52;
    const step = size * 1.75;
    const [top, height] = [250, 170 + rows.length * step];
    card(ctx, 72, top, 1776, height, () => {
      ctx.font = `700 40px "${FONT.mono}"`;
      ctx.fillStyle = COLOR.quiet;
      ctx.fillText(file, 116, top + 72);
      const start = top + 118;
      let left = Math.floor(rows.reduce((sum, { part }) => sum + part.length, 0) * ramp(t, ...TYPED));
      rows.forEach(({ sign, part, first }, row) => {
        if (left <= 0) return;
        const shown = part.slice(0, left);
        left -= part.length;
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
        if (first) ctx.fillText(sign, 100, y + step * 0.68);
        ctx.fillStyle = sign === "+" ? COLOR.text : COLOR.quiet;
        ctx.fillText(shown, 100 + size * 1.2, y + step * 0.68);
      });
    });
    if (this.story.landed.placeholder) placeholder(ctx);
  },

  /** The same place, from the same camera: the ground gets its new look from left to right. */
  repaint(ctx, t) {
    this.old.draw(ctx, t);
    const edge = 1920 * inOut(ramp(t - MERGED, 0.05, 0.75));
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, edge, 1080);
    ctx.clip();
    this.fresh.draw(ctx, t);
    ctx.restore();
    if (edge < 1920) {
      ctx.fillStyle = COLOR.gold;
      ctx.fillRect(edge - 5, 0, 10, 1080);
    }
  },

  merged(ctx, s, number, title) {
    shade(ctx, "bottom", 0.62, 0.9);
    fade(ctx, ramp(s, 0, 0.06), (layer) => {
      const land = lerp(1.35, 1, outBack(ramp(s, 0, 0.22)));
      layer.translate(960, 800);
      layer.scale(land, land);
      const width = Math.max(1000, Math.min(1760, measure(layer, title, 58) + 160));
      card(layer, -width / 2, -190, width, 370, null, { radius: 56, fill: "rgba(18, 48, 31, 0.96)", edge: COLOR.win });
      say(layer, 9, ["Merged"], { x: 0, y: 6, size: 180, color: COLOR.win });
      const line = `#${number}  ${title}`;
      say(layer, 9, [line], { x: 0, y: 116, size: Math.min(58, (58 * (width - 110)) / measure(layer, line, 58)) });
    });
  },
};
