// What this film adds to the shared look: one colour for each kind of feeling, and code.
import { COLOR, FONT, fade as whole, say } from "../dendrology/look.js";
import { ramp } from "../lib/ease.js";

export { COLOR, FONT, measure, say, card } from "../dendrology/look.js";
export const TONE = { good: COLOR.win, mixed: COLOR.gold, bad: "#ff7a59" };
const TONES = { curiosity: "good", joy: "good", satisfaction: "good", impressed: "good", tension: "mixed", surprise: "mixed", confusion: "bad", frustration: "bad", boredom: "bad", disappointment: "bad" };
export const toneOf = (emotion) => TONE[TONES[emotion]];
/** `fade` of the shared look, and what `paint` moves or scales ends with it. */
export const fade = (ctx, alpha, paint) => whole(ctx, alpha, (layer) => {
  layer.save();
  paint(layer);
  layer.restore();
});
export const capital = (word) => word[0].toUpperCase() + word.slice(1);

/** Breaks `text` into lines no wider than `width` at `size`. */
export function wrap(ctx, text, size, width) {
  ctx.save();
  ctx.font = `600 ${size}px "${FONT.body}"`;
  ctx.letterSpacing = `${(-0.015 * size).toFixed(2)}px`;
  const lines = [""];
  for (const word of text.split(" ")) {
    const longer = `${lines.at(-1)} ${word}`.trim();
    if (lines.at(-1) && ctx.measureText(longer).width > width) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  ctx.restore();
  return lines;
}

/** Text that is typed from `from` to `to`, with a caret that stays until `until`. Lines keep their places. */
export function type(ctx, t, lines, { x, y, size, leading = 1.25, from, to, until = to + 0.3, mono = false, color = COLOR.text }) {
  const whole = lines.join("").length;
  let left = Math.floor(whole * ramp(t, from, to) + 1e-6);
  ctx.save();
  ctx.font = mono ? `700 ${size}px "${FONT.mono}"` : `600 ${size}px "${FONT.body}"`;
  if (!mono) ctx.letterSpacing = `${(-0.015 * size).toFixed(2)}px`;
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  ctx.fillStyle = color;
  let caret = [x, y];
  lines.forEach((line, row) => {
    if (left <= 0 && row) return;
    const shown = line.slice(0, Math.max(0, left));
    left -= line.length;
    ctx.fillText(shown, x, y + row * size * leading);
    caret = [x + ctx.measureText(shown).width + size * 0.08, y + row * size * leading];
  });
  if (t < until) {
    ctx.fillStyle = COLOR.gold;
    ctx.fillRect(caret[0], caret[1] - size * 0.8, size * 0.07, size);
  }
  ctx.restore();
}

/** Small print, readable but quiet. */
export const small = (ctx, t, text, options = {}) => say(ctx, t, [text], { x: 72, y: 1020, size: 40, align: "left", color: "#d3d6e0", stagger: 0.01, ...options });
