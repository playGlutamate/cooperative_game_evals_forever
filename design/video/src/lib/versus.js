import { clamp, lerp, out, ramp } from "./ease.js";
import { COLOR } from "./theme.js";
import { backdrop } from "./type.js";

const MOVES = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };

export const alpha = (hex, a) => hex + Math.round(clamp(a) * 255).toString(16).padStart(2, "0");

let sheet;

/** Lays the scene's background over part of the picture. `k` 1 hides it, so things can ease in, out or back. */
export function veil(ctx, time, k, x = 0, y = 0, width = 1920, height = 1080) {
  if (k <= 0) return;
  sheet ??= new OffscreenCanvas(1920, 1080);
  backdrop(sheet.getContext("2d"), time);
  ctx.save();
  ctx.globalAlpha *= clamp(k);
  ctx.drawImage(sheet, x, y, width, height, x, y, width, height);
  ctx.restore();
}

/** A ring that closes in on `x, y` to say "look here". `k` runs 0 to 1. */
export function lookHere(ctx, x, y, k, { color = COLOR.gold, radius = 70 } = {}) {
  if (k <= 0 || k >= 1) return;
  ctx.save();
  ctx.globalAlpha = Math.min(1, k * 5, (1 - k) * 4);
  ctx.strokeStyle = color;
  ctx.lineWidth = 8;
  ctx.beginPath();
  ctx.arc(x, y, lerp(radius * 1.6, radius, out(clamp(k * 2))), 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

/** How many recorded moves have started at `t`, and how far the latest one has got. */
export function moveAt(t, times, length = 0.2) {
  let n = 0;
  while (n < times.length && t >= times[n]) n++;
  if (!n) return { n: 0, k: 1 };
  const gap = (times[n] ?? Infinity) - times[n - 1];
  return { n, k: ramp(t, times[n - 1], times[n - 1] + Math.min(length, gap * 0.85)) };
}

const stateAfter = (run, n) => (n ? run.steps[n - 1].state : run.initial_state);

/**
 * The recorded state after `n` moves, with the last move `k` of the way through. A move that changed nothing shows
 * as a small bump. Sheep are matched by value, so this fits levels where each value is used once.
 */
export function tween(run, n, k) {
  const after = stateAfter(run, n);
  if (!n || k >= 1) return after;
  const before = stateAfter(run, n - 1);
  const { name, player } = run.steps[n - 1].action;
  const [dx, dy] = MOVES[name];
  const e = out(k);
  const players = after.players.map(([x, y], i) => {
    const [px, py] = before.players[i];
    if (i !== player || px !== x || py !== y) return [lerp(px, x, e), lerp(py, y, e)];
    const bump = 0.16 * Math.sin(Math.PI * k);
    return [x + dx * bump, y + dy * bump];
  });
  const sheep = before.sheep.map(([x, y, value]) => {
    const next = after.sheep.find((s) => s[2] === value) ?? [x + dx, y + dy];
    return [lerp(x, next[0], e), lerp(y, next[1], e), value];
  });
  return { ...after, players, sheep };
}
