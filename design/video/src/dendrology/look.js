// This film's words and surfaces, on the dark look and the one typeface that it shares with the Carrot Count Sheep trailer.
// Words rise a little and fade in, one after another, and settle without a bounce.
import { stamp as land } from "../lib/chapter.js";
import { lerp, out, ramp } from "../lib/ease.js";
import { COLOR as SHARED, FONT, face } from "../lib/theme.js";

export { chapter } from "../lib/chapter.js";
export { FONT };

/** Less glow and shade than the other trailer: here the pixels themselves are the subject. No flash on a cut. */
export const FINISH = { bloom: 0.1, flash: 0, vignette: 0.15 };
export const COLOR = {
  ...SHARED,
  text: SHARED.paper,
  quiet: "#a9adba", // Small print and labels.
  panel: "#151821",
  shelf: "#2b3550", // Behind bare sprites, whose outlines are nearly black.
  edge: "#39415a",
  code: "#8fd0ff",
  faint: "#7c89ab",
};

/** The result of a challenge. It settles into place instead of slamming down. */
export const stamp = (ctx, t, options) => land(ctx, t, { from: 1.15, ...options });

/** The width of `text` at `size`. */
export function measure(ctx, text, size) {
  ctx.save();
  face(ctx, size);
  const { width } = ctx.measureText(text);
  ctx.restore();
  return width;
}

/** A dark table with a little light on it. */
export function backdrop(ctx, x = 960, y = 540) {
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(0, 0, 1920, 1080);
  const light = ctx.createRadialGradient(x, y, 100, x, y, 1100);
  light.addColorStop(0, "#1d2330");
  light.addColorStop(1, "rgba(11,13,18,0)");
  ctx.fillStyle = light;
  ctx.fillRect(0, 0, 1920, 1080);
}

/**
 * Write `lines`, `t` seconds after they start. Wrap accent words in stars: ["Both agents choose *in secret*"].
 * `y` is the first baseline. `leave` is when they fade away again.
 */
export function say(ctx, t, lines, { x = 960, y = 540, size = 96, align = "center", color = COLOR.text, accent = COLOR.gold, stagger = 0.07, leading = 1.16, leave = Infinity } = {}) {
  ctx.save();
  face(ctx, size);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  const base = ctx.globalAlpha * (leave === Infinity ? 1 : 1 - ramp(t, leave, leave + 0.2));
  const space = ctx.measureText(" ").width;
  let count = 0;
  lines.forEach((line, row) => {
    let marked = false;
    const words = line.split(" ").map((raw) => {
      const opens = raw.startsWith("*");
      const hot = marked || opens;
      const body = opens ? raw.slice(1) : raw;
      marked = hot && !body.includes("*");
      const text = body.replace("*", "");
      return { text, hot, width: ctx.measureText(text).width };
    });
    const total = words.reduce((sum, w) => sum + w.width, space * (words.length - 1));
    let at = align === "center" ? x - total / 2 : align === "right" ? x - total : x;
    for (const { text, hot, width } of words) {
      const start = count++ * stagger;
      ctx.globalAlpha = base * ramp(t, start, start + 0.22);
      ctx.fillStyle = hot ? accent : color;
      ctx.fillText(text, at, y + row * size * leading + size * 0.2 * (1 - out(ramp(t, start, start + 0.35))));
      at += width + space;
    }
  });
  ctx.restore();
}

const spare = [];

/** Paint a whole picture at one `alpha`, so what overlaps inside it does not show through. `paint` gets the context to draw on. */
export function fade(ctx, alpha, paint) {
  if (alpha <= 0) return;
  if (alpha >= 1) return paint(ctx);
  const layer = spare.pop() ?? Object.assign(document.createElement("canvas"), { width: 1920, height: 1080 }).getContext("2d");
  layer.reset();
  layer.setTransform(ctx.getTransform());
  paint(layer);
  ctx.save();
  ctx.resetTransform();
  ctx.globalAlpha *= alpha;
  ctx.drawImage(layer.canvas, 0, 0);
  ctx.restore();
  spare.push(layer);
}

/** A framed panel. `draw` paints inside its rounded corners. */
export function card(ctx, x, y, width, height, draw, { radius = 18, fill = COLOR.panel, edge = COLOR.edge } = {}) {
  const outline = new Path2D();
  outline.roundRect(x, y, width, height, radius);
  ctx.save();
  ctx.fillStyle = fill;
  ctx.fill(outline);
  ctx.save();
  ctx.clip(outline);
  draw?.();
  ctx.restore();
  ctx.strokeStyle = edge;
  ctx.lineWidth = 6;
  ctx.stroke(outline);
  ctx.restore();
}

/** A model's own words, `t` seconds after they appear: a small label over the quote. `y` is the top. */
export function quote(ctx, t, { x, y, width, label, text, size = 44 }) {
  if (t < 0) return;
  ctx.save();
  face(ctx, size);
  const lines = [""];
  for (const word of text.split(" ")) {
    const longer = `${lines.at(-1)} ${word}`.trim();
    if (ctx.measureText(longer).width > width - 40) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  ctx.globalAlpha *= ramp(t, 0, 0.22);
  ctx.translate(0, lerp(24, 0, out(ramp(t, 0, 0.4))));
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  face(ctx, 34);
  ctx.fillStyle = COLOR.gold;
  ctx.fillText(label, x, y + 30);
  face(ctx, size);
  ctx.fillStyle = COLOR.text;
  lines.forEach((line, i) => ctx.fillText(line, x, y + 48 + size * (1.1 + i * 1.25)));
  ctx.restore();
}
