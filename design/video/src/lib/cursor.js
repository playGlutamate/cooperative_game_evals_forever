// The mouse pointer and the ring a click leaves, for `play`.
import { lerp, out } from "./ease.js";
import { COLOR } from "./theme.js";

export function ripple(ctx, age, x, y, reach = 95) {
  if (age < 0 || age > 0.4) return;
  const k = age / 0.4;
  ctx.save();
  ctx.strokeStyle = COLOR.hot;
  ctx.globalAlpha = 1 - k;
  ctx.lineWidth = lerp(16, 2, k);
  ctx.beginPath();
  ctx.arc(x, y, 14 + out(k) * reach, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

/** An arrow whose tip is at (x, y). `press` is 0..1. */
export function cursor(ctx, x, y, press, size = 92) {
  ctx.save();
  ctx.translate(x, y);
  const s = (size / 24) * (1 - 0.22 * press);
  ctx.scale(s, s);
  ctx.beginPath();
  for (const [px, py] of [[0, 0], [0, 20], [4.6, 15.8], [7.8, 23], [11.4, 21.4], [8.3, 14.4], [14.4, 14.2]]) ctx.lineTo(px, py);
  ctx.closePath();
  ctx.lineJoin = "round";
  ctx.shadowColor = "rgba(0,0,0,.55)";
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 10 * (1 - press);
  ctx.strokeStyle = COLOR.ink;
  ctx.lineWidth = 3.4;
  ctx.stroke();
  ctx.shadowColor = "transparent";
  ctx.fillStyle = press > 0.4 ? COLOR.hot : COLOR.paper;
  ctx.fill();
  ctx.restore();
}
