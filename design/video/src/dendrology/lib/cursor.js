// The mouse pointer, plus the captions and backdrop that `play` and `multiview` share.
import { lerp, out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "./theme.js";

/** Big type with a hard drop edge. `parts` is a list of [text, colour] drawn on one line. */
export function caption(ctx, parts, x, y, size, { align = "left" } = {}) {
  ctx.save();
  ctx.font = `${size}px "${FONT.display}"`;
  ctx.lineJoin = "round";
  ctx.lineWidth = size * 0.16;
  ctx.strokeStyle = COLOR.ink;
  const width = parts.reduce((sum, [text]) => sum + ctx.measureText(text).width, 0);
  const from = align === "center" ? x - width / 2 : align === "right" ? x - width : x;
  for (const drop of [0, size * 0.055]) ctx.strokeText(parts.map(([text]) => text).join(""), from, y + drop);
  let at = from;
  for (const [text, colour] of parts) {
    ctx.fillStyle = colour;
    ctx.fillText(text, at, y);
    at += ctx.measureText(text).width;
  }
  ctx.restore();
}

/** Who is playing, at the top right on the line where the chapter title docks. */
export function player(ctx, name) {
  caption(ctx, [[name, COLOR.gold]], 1824, 120, 44, { align: "right" });
}

/** A dark table with a little light on it, centred on (x, y). */
export function backdrop(ctx, x, y) {
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(0, 0, 1920, 1080);
  const light = ctx.createRadialGradient(x, y, 100, x, y, 1100);
  light.addColorStop(0, "#1d2330");
  light.addColorStop(1, "rgba(11,13,18,0)");
  ctx.fillStyle = light;
  ctx.fillRect(0, 0, 1920, 1080);
}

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

/** Fades and settles what follows into place from `start`. Call inside save/restore. */
export function arrive(ctx, t, start, rise = 24) {
  const k = ramp(t, start, start + 0.1);
  ctx.globalAlpha *= k;
  ctx.translate(0, rise * (1 - out(k)));
}
