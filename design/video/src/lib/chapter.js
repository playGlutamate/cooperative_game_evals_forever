// What all four challenges share: the title that opens one, the result pill that ends one, and the outline that marks the pen.
import { inOut, lerp, out, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";
import { measure } from "./type.js";

/**
 * "Challenge 1" over its title, `t` seconds into its scene. It rises in at the centre, holds, and by 1.2 s it has docked
 * at the top left, where it stays. Bring the picture in from 0.95 s, so the two never overlap.
 */
export function chapter(ctx, t, number, title) {
  if (t < 0) return;
  const go = inOut(ramp(t, 0.85, 1.2));
  const label = `Challenge ${number}`;
  const size = Math.min(132, (132 * 1640) / measure(ctx, title, 132));
  const place = (text, width, big, small, from, to, color, delay) => {
    const k = out(ramp(t, delay, delay + 0.4));
    if (k <= 0) return;
    const now = lerp(big, small, go);
    ctx.save();
    ctx.globalAlpha *= ramp(t, delay, delay + 0.25);
    ctx.font = `600 ${now}px "${FONT.display}"`;
    ctx.fillStyle = color;
    ctx.textAlign = "left";
    ctx.fillText(text, lerp(960 - (width * big) / 200, 96, go), lerp(from, to, go) + big * 0.22 * (1 - k));
    ctx.restore();
  };
  place(label, measure(ctx, label, 100), 54, 36, 452, 86, COLOR.hot, 0);
  place(title, measure(ctx, title, 100), size, 58, 600, 150, COLOR.ink, 0.1);
}

/** The result of a challenge, `t` seconds after it lands, centred on `x, y`: a pill such as "Solved in 41 inputs". */
export function stamp(ctx, t, { x, y, passed, note, scale = 1 }) {
  if (t < 0) return;
  const text = note ?? (passed ? "Passed" : "Failed");
  const k = out(ramp(t, 0, 0.4));
  const width = measure(ctx, text, 46) + 150;
  ctx.save();
  ctx.translate(x, y + 18 * (1 - k));
  ctx.scale(scale, scale);
  ctx.globalAlpha *= ramp(t, 0, 0.2);
  ctx.fillStyle = passed ? COLOR.win : COLOR.fail;
  ctx.beginPath();
  ctx.roundRect(-width / 2, -46, width, 92, 46);
  ctx.fill();
  ctx.strokeStyle = ctx.fillStyle = "#fff";
  ctx.lineWidth = 8;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.beginPath();
  const left = -width / 2 + 60;
  for (const [dx, dy, pen] of passed ? [[-14, 0, 0], [-4, 12, 1], [16, -12, 1]] : [[-12, -12, 0], [12, 12, 1], [12, -12, 0], [-12, 12, 1]]) {
    if (pen) ctx.lineTo(left + dx, dy);
    else ctx.moveTo(left + dx, dy);
  }
  ctx.stroke();
  ctx.font = `600 46px "${FONT.display}"`;
  ctx.textAlign = "left";
  ctx.fillText(text, left + 38, 16);
  ctx.restore();
}

/** The yellow frame round the pen. `x, y` is the top left corner of its cell. */
export function outlinePen(ctx, x, y, tile) {
  const line = Math.max(4, tile * 0.05);
  ctx.save();
  ctx.strokeStyle = COLOR.gold;
  ctx.lineWidth = line;
  ctx.strokeRect(x + line / 2, y + line / 2, tile - line, tile - line);
  ctx.restore();
}
