// The film's type and surfaces. One calm typeface in sentence case, black with one accent. Words rise a little and fade in,
// one after another, and settle without a bounce. No outlines, glows, drop shadows on type, or all capitals.
import { lerp, out, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";

/** The width of `text` at `size`, in the title weight. */
export function measure(ctx, text, size, weight = 600) {
  ctx.save();
  ctx.font = `${weight} ${size}px "${FONT.display}"`;
  const { width } = ctx.measureText(text);
  ctx.restore();
  return width;
}

/** The background of every scene: near white, easing into sky at the bottom right. `time` lets it breathe very slowly. */
export function backdrop(ctx, time = 0) {
  const [white, haze, sky] = COLOR.sky;
  ctx.save();
  ctx.fillStyle = white;
  ctx.fillRect(0, 0, 1920, 1080);
  const wash = ctx.createLinearGradient(0, 380, 0, 1080);
  wash.addColorStop(0, "rgba(234, 245, 255, 0)");
  wash.addColorStop(0.5, haze);
  wash.addColorStop(1, "#d6eaff");
  ctx.fillStyle = wash;
  ctx.fillRect(0, 0, 1920, 1080);
  const x = 1980 + 60 * Math.sin(time * 0.5);
  const glow = ctx.createRadialGradient(x, 1180, 0, x, 1180, 1150);
  glow.addColorStop(0, sky);
  glow.addColorStop(0.45, "rgba(181, 218, 255, 0.55)");
  glow.addColorStop(1, "rgba(181, 218, 255, 0)");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 1920, 1080);
  ctx.restore();
}

/**
 * Write `lines`, `t` seconds after they start. Wrap accent words in stars: ["It only gets *10 photos*"].
 * `y` is the first baseline. `leave` is when they fade away again. Returns the seconds until the last word has settled.
 */
export function say(ctx, t, lines, { x = 960, y = 540, size = 96, align = "center", weight = 600, color = COLOR.ink, accent = COLOR.hot, stagger = 0.07, leading = 1.16, leave = Infinity } = {}) {
  ctx.save();
  ctx.font = `${weight} ${size}px "${FONT.display}"`;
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
      ctx.globalAlpha = base * ramp(t, start, start + 0.25);
      ctx.fillStyle = hot ? accent : color;
      ctx.fillText(text, at, y + row * size * leading + size * 0.22 * (1 - out(ramp(t, start, start + 0.4))));
      at += width + space;
    }
  });
  ctx.restore();
  return (count - 1) * stagger + 0.4;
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

/** A floating card with a soft shadow. `draw` paints inside its rounded corners. */
export function card(ctx, x, y, width, height, draw, { radius = 28, fill = "#fff" } = {}) {
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, radius);
  ctx.save();
  ctx.shadowColor = "rgba(38, 74, 120, 0.22)";
  ctx.shadowBlur = 60;
  ctx.shadowOffsetY = 22;
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.restore();
  ctx.clip();
  draw?.();
  ctx.restore();
}

/** A model's own words, `t` seconds after they appear: a small label over a chat bubble. `y` is the top. Returns its height. */
export function quote(ctx, t, { x, y, width, label, text, size = 44 }) {
  ctx.save();
  ctx.font = `500 ${size}px "${FONT.body}"`;
  const lines = [""];
  for (const word of text.split(" ")) {
    const longer = `${lines.at(-1)} ${word}`.trim();
    if (ctx.measureText(longer).width > width - size * 1.8) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  const height = lines.length * size * 1.3 + size * 1.25;
  const k = out(ramp(t, 0, 0.4));
  if (t >= 0) {
    ctx.globalAlpha *= ramp(t, 0, 0.22);
    ctx.translate(0, lerp(24, 0, k));
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.font = `600 30px "${FONT.body}"`;
    ctx.fillStyle = COLOR.quiet;
    ctx.fillText(label, x + 8, y + 26);
    ctx.fillStyle = COLOR.bubble;
    ctx.beginPath();
    ctx.roundRect(x, y + 48, width, height, 34);
    ctx.fill();
    ctx.font = `500 ${size}px "${FONT.body}"`;
    ctx.fillStyle = COLOR.ink;
    lines.forEach((line, i) => ctx.fillText(line, x + size * 0.9, y + 48 + size * 1.55 + i * size * 1.3));
  }
  ctx.restore();
  return height + 48;
}
