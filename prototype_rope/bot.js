import { copy as clone, level, step, LONG, REACH, now } from "./sim.js";
const H = level.holds;
// The hold that this pair should take next, seen from the one who holds: the highest in reach that is above.
export function goal(s, holder) {
  const me = H[holder.on]; let best = null;
  H.forEach((h, k) => {
    if (s.gone[k] > 0 || k === holder.on) return;
    const d = Math.hypot(h.x - me.x, h.y - me.y);
    if (h.y > me.y + 20 && d < LONG + 4 && (best === null || h.y > H[best].y)) best = k;
  });
  return best;
}
// Would we land on a new lantern if both let go right now?
export function leap(s, i) {
  if (Math.abs(s.p[1 - i].vx) + Math.abs(s.p[1 - i].vy) < 500 * now.q) return false;
  const t = clone(s), lit = s.lit, falls = s.falls, act = [{ hold: true, lean: 0, reel: 0 }, { hold: true, lean: 0, reel: 0 }];
  act[i].hold = false; step(t, act); act[i].hold = true;
  for (let n = 0; n < 200; n++) { step(t, act); if (t.lit > lit) return true; if (t.falls > falls || t.p.some((q) => q.on !== null)) return false; }
  return false;
}
export function bot(s, i) {
  const me = s.p[i], other = s.p[1 - i], act = { hold: true, lean: 0, reel: 0 };
  if (me.on !== null && other.on !== null) {
    // The lower one flies. On the same height the second one does.
    const lower = me.y < other.y - 5 || (Math.abs(me.y - other.y) <= 5 && i === 1);
    if (lower && s.p.some((q) => q.on !== level.top)) act.hold = false;
    act.reel = 0;
    return act;
  }
  if (me.on !== null) { // Pull while they pass below, pay out at the ends.
    const dx = other.x - me.x, dy = other.y - me.y, d = Math.hypot(dx, dy) || 1, k = goal(s, me), t = k === null ? null : H[k];
    const round = (other.vx * -dy + other.vy * dx) / d, low = dy < -0.6 * d;
    if (k === null && s.p[i].on !== level.top && leap(s, i)) act.hold = false;
    const want = t ? Math.min(LONG, Math.hypot(t.x - me.x, t.y - me.y) + 6) : LONG;
    if (me.on === level.top) { act.reel = 1; return act; } // Nothing left to climb: bring them in.
    if (low && Math.abs(round) > 60 * now.q) act.reel = 1;
    else if (s.rope < want && (Math.abs(round) < 240 * now.q || dy > 0.2 * d)) act.reel = -1;
    return act;
  }
  // Flying: lean the way I swing, and take a hold only if it is a step up.
  act.lean = me.vx > 0 ? 1 : -1;
  if (other.on === null) return act; // Both in the air: take whatever comes.
  if (other.on === level.top) return act; // They give me a hand.
  if (other.on !== null) {
    const k = goal(s, other), near = H.findIndex((h, n) => Math.hypot(h.x - me.x, h.y - me.y) < REACH + 14);
    act.hold = near >= 0 && (near === k || near === level.top || H[near].y > other.y + 20);
  }
  return act;
}
