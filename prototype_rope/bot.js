import { copy as clone, level, step, turn, LONG, DT, now } from "./sim.js";
const H = level.holds;
// The hold that this pair should take next, seen from the one who holds: the highest in reach that is above.
export function goal(s, holder, soon = false) {
  const me = H[holder.on]; let best = null;
  H.forEach((h, k) => {
    if (s.gone[k] > 0 && !soon || k === holder.on) return;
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
// Where the one who flies would go if both let go now: every sixth step, until something catches them.
export function arc(s) {
  const i = s.p[0].on !== null ? 0 : 1, t = clone(s), path = [], act = [{ hold: true, lean: 0, reel: 0 }, { hold: true, lean: 0, reel: 0 }];
  // It takes a moment from seeing to letting go.
  for (let n = 0; n < now.LEAD / DT; n++) step(t, act);
  act[i].hold = false; step(t, act); act[i].hold = true;
  for (let n = 0; n < 200; n++) { step(t, act); if (t.falls > s.falls) break; if (n % 6 === 0) path.push([t.p[1 - i].x, t.p[1 - i].y]); if (t.p.some((q) => q.on !== null)) return { path, lands: t.lit > s.lit }; }
  return { path, lands: false };
}
// The last gap: the one who holds has nothing left in reach.
export const gap = (s) => { const h = s.p.find((q) => q.on !== null), f = s.p.find((q) => q.on === null); return Boolean(h && f && h.on !== level.top && goal(s, h, true) === null); };
export function bot(s, i) {
  const me = s.p[i], other = s.p[1 - i], act = { hold: true, lean: 0, reel: 0 };
  if (me.on !== null && other.on !== null) {
    act.hold = turn(s) !== i;
    return act;
  }
  if (me.on !== null) { // Pull while it glows, and let go together when that lands on the lantern.
    // Enough speed to pass the next hold? Then no more, or they whirl around it. At the gap: enough to fly.
    const k = goal(s, me), climb = k === null ? 230 : H[k].y - me.y + now.SPARE, energy = (other.vx * other.vx + other.vy * other.vy) / 2 + now.G * (other.y - me.y), enough = energy > now.G * climb;
    // It pulls a little longer or shorter every few seconds. Always the same pull would lead to always the same circle.
    const dx = other.x - me.x, dy = other.y - me.y, d = Math.sqrt(dx * dx + dy * dy), low = [0.35, 0.6, 0.45, 0.75, 0.2][Math.floor(s.time / 3) % 5];
    act.reel = me.on === level.top || s.taut && dy < -low * d && s.pull > 0.6 * now.G && !enough ? 1 : 0;
    // Fast enough, but on too long a rope? Then bring them onto the circle that passes the hold.
    if (enough && k !== null && s.rope > Math.sqrt((H[k].x - me.x) ** 2 + (H[k].y - me.y) ** 2) + 25) act.reel = 1;
    // The last gap. Playing for blue, it brings its partner up and then flies itself: letting go is the best moment of the climb.
    if (gap(s) && i === 1 && me.on > other.best) { act.reel = 1; return act; }
    if (gap(s) && leap(s, i)) act.hold = false;
    return act;
  }
  // Flying: lean the way I swing, and take a hold only if it is a step up.
  act.lean = me.vx > 0 ? 1 : -1;
  return act;
}
