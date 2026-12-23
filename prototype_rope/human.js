// A rough stand-in for a person: sees what was there `late` seconds ago, and changes keys with `sloppy` error. Works the rope by the one rule on the screen.
import { start, step, level, DT, now, tune, copy, LONG, glow } from "./sim.js"; import { bot, leap, arc, gap } from "./bot.js";
export const reseed = (n) => { seed = n; }; let seed; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
export function person(late, sloppy, rule) { const past = []; let act = { hold: true, lean: 0, reel: 0 }, next = null, at = 0; return (s, i) => { past.push(copy(s)); if (past.length > late / DT + 1) past.shift(); const o = past[0]; const w = rule(o, i); const key = JSON.stringify(w); if (key !== JSON.stringify(next)) { next = w; at = s.time + rnd() * sloppy * (rnd() < 0.2 ? 2 : 1); } if (s.time >= at) act = next; return act; }; }
export const rhythm = (s, i) => { const b = bot(s, i); const me = s.p[i], o = s.p[1 - i]; if (me.on === null) return { hold: true, lean: b.lean, reel: 0 }; if (o.on !== null) return b; const v = Math.hypot(o.vx, o.vy), low = o.y < me.y - 0.6 * s.rope; return { hold: b.hold, lean: 0, reel: low && v > 200 * now.q ? 1 : v < 300 * now.q || o.y > me.y + 0.3 * s.rope ? -1 : 0 }; };
const handsOff = (r) => (s, i) => { const b = rhythm(s, i); return { ...b, reel: r ?? b.reel }; };
const other = { "rhythm": rhythm, "never": handsOff(0), "in only": handsOff(1), "out only": handsOff(-1) };
// Knows only what the page says: pull when it glows, pay out when the partner is above, let go when the dots touch the lantern.
export const obedient = (s, i) => {
  const me = s.p[i], o = s.p[1 - i];
  if (me.on === null) return { hold: true, lean: me.vx > 0 ? 1 : -1, reel: 0 };
  if (o.on !== null) return { hold: !(me.y < o.y - 5 || (Math.abs(me.y - o.y) <= 5 && i === 1)), lean: 0, reel: me.on === level.top ? 1 : 0 };
  if (me.on === level.top) return { hold: true, lean: 0, reel: 1 };
  if (gap(s) && arc(s).lands) return { hold: false, lean: 0, reel: 0 };
  return { hold: true, lean: 0, reel: glow(s) > 0.3 ? 1 : 0 };
};
// Sees the scene `late` seconds ago and is off by up to `sloppy` more.
