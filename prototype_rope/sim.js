// Two climbers on one rope. y grows upwards. Only + - * / and sqrt, so Python can do the very same sums.
// `now` can be changed while we look for the right speed. Speeds follow the square root of the gravity.
export const DT = 1 / 120, LONG = 210, SHORT = 70, HAND = 100, REACH = 36, CRUMBLE = 7, REGROW = 3;
export const now = {};
export function tune(G, arms = 9) { const q = Math.sqrt(G / 1300); Object.assign(now, { G, REEL: 330 * q, LEAN: 200 * q * q, ARMS: arms * G, q }); }
tune(900);
export const level = {
  // kind: "lantern" is safe and is where you come back to, "crack" crumbles while somebody hangs on it.
  holds: [
    [450, 120, "lantern"],
    [330, 205, "rock"], [455, 290, "rock"], [335, 380, "rock"], [215, 465, "rock"],
    [330, 555, "lantern"],
    [460, 630, "crack"], [585, 715, "rock"], [465, 800, "crack"], [340, 885, "rock"],
    [450, 975, "lantern"],
    [760, 990, "lantern"],
  ].map(([x, y, kind]) => ({ x, y, kind })),
  top: 11,
};
export function start(from = 0) {
  const h = level.holds, side = from;
  return {
    time: 0, rope: 150, taut: false, pull: 0, lit: from, falls: 0, won: false,
    wear: h.map(() => 0), gone: h.map(() => 0),
    p: [{ x: h[from].x, y: h[from].y, vx: 0, vy: 0, on: from, best: from, left: 0 }, { x: h[side].x, y: h[side].y, vx: 0, vy: 0, on: side, best: side, left: 0 }],
  };
}
export const copy = (s) => ({ ...s, wear: [...s.wear], gone: [...s.gone], p: s.p.map((q) => ({ ...q })) });
// input: [{ hold: bool, lean: -1..1, reel: -1 out, 0, 1 in }, ...]
export function step(s, input) {
  if (s.won) return;
  s.time += DT;
  const holds = level.holds, [a, b] = s.p;
  s.p.forEach((q, i) => {
    if (q.on !== null && !input[i].hold) q.on = null;
    if (q.on !== null && holds[q.on].kind === "crack" && (s.wear[q.on] += DT) > CRUMBLE) { s.gone[q.on] = REGROW; s.wear[q.on] = 0; q.on = null; }
  });
  s.gone.forEach((t, i) => { if (t > 0) s.gone[i] = Math.max(0, t - DT); });
  s.wear.forEach((t, i) => { if (t > 0 && a.on !== i && b.on !== i) s.wear[i] = Math.max(0, t - DT); });
  // Whoever holds works the rope.
  let reel = 0;
  s.p.forEach((q, i) => { if (q.on !== null) reel += input[i].reel; });
  reel = Math.max(-1, Math.min(1, reel));
  // Arms are only so strong. When a partner whirls too fast, the rope slips out by itself.
  const pivot = a.on !== null ? a : b, away = pivot === a ? b : a;
  s.pull = away.on === null && s.taut ? (away.vx * away.vx + away.vy * away.vy) / s.rope : 0;
  if (s.pull > now.ARMS) reel = -1;
  const before = s.rope;
  s.rope = Math.max(Math.min(SHORT, s.rope), Math.min(LONG, s.rope - reel * now.REEL * DT));
  s.p.forEach((q, i) => {
    if (q.on !== null) { q.vx = q.vy = 0; return; }
    q.vy -= now.G * DT;
    q.vx += input[i].lean * now.LEAN * DT;
  });
  for (const q of s.p) if (q.on === null) { q.x += q.vx * DT; q.y += q.vy * DT; }
  const dx = b.x - a.x, dy = b.y - a.y, far = Math.sqrt(dx * dx + dy * dy);
  const wa = a.on === null ? 1 : 0, wb = b.on === null ? 1 : 0;
  s.taut = far >= s.rope - 0.5;
  if (wa + wb === 0) s.rope = Math.max(s.rope, Math.min(LONG, far)); // It cannot be shorter than the gap.
  else if (far > s.rope) {
    // Back onto the rope, and no speed left along it, except the speed of the hands that pull.
    const nx = dx / far, ny = dy / far, over = (far - s.rope) / (wa + wb);
    a.x += over * nx * wa; a.y += over * ny * wa; b.x -= over * nx * wb; b.y -= over * ny * wb;
    const out = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny, want = (s.rope - before) / DT;
    if (out > want) { const j = (out - want) / (wa + wb); a.vx += j * nx * wa; a.vy += j * ny * wa; b.vx -= j * nx * wb; b.vy -= j * ny * wb; }
  }
  s.p.forEach((q, i) => {
    if (q.on !== null) return;
    if (!input[i].hold) { q.open = true; return; }
    for (let k = 0; k < holds.length; k++) {
      const h = holds[k];
      const o = s.p[1 - i];
      if (o.on !== null && Math.sqrt((o.x - h.x) ** 2 + (o.y - h.y) ** 2) > LONG + 6) continue; // The rope is too short.
      if (s.gone[k] > 0 || s.p[1 - i].on === k && h.kind !== "lantern") continue;
      // Not what you have just left, and not back to the partner whom you have just left.
      // While your partner holds, only what is above them: a lower hold would just stop your swing.
      if (o.on !== null && o.on !== k && h.y < holds[o.on].y + 5) continue;
      if (q.not === k && s.time - q.left < 1 || o.on === k && k <= q.best) continue;
      if ((q.x - h.x) ** 2 + (q.y - h.y) ** 2 < (o.on === k ? HAND * HAND : REACH * REACH)) {
        q.on = k; q.x = h.x; q.y = h.y; q.vx = q.vy = 0; if (h.kind === "lantern") q.best = k;
        if (h.kind === "lantern" && k > s.lit) s.lit = k;
        break;
      }
    }
  });
  s.p.forEach((q) => { if (q.on !== null) { q.not = q.on; q.left = s.time; } });
  if (s.p.every((q) => q.on === level.top)) s.won = true;
  const floor = holds[s.lit].y - 520;
  if (a.on === null && b.on === null && a.y < floor + 120 && b.y < floor + 120) { const f = s.falls + 1, t = s.time, lit = s.lit; Object.assign(s, start(lit)); s.falls = f; s.time = t; }
}
