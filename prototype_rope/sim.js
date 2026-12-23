// Two climbers on one rope. y grows upwards. Only + - * / and sqrt, so Python can do the very same sums.
export const DT = 1 / 120, G = 1300, LONG = 210, SHORT = 70, HAND = 100, ARMS = 8000, REEL = 330, LEAN = 260, REACH = 30, CRUMBLE = 2.6, REGROW = 3;
export const level = {
  // kind: "lantern" is safe and is where you come back to, "crack" crumbles while somebody hangs on it.
  holds: [
    [390, 120, "lantern"], [510, 120, "lantern"],
    [330, 250, "rock"], [470, 350, "rock"], [330, 450, "rock"], [210, 560, "rock"],
    [370, 640, "lantern"],
    [530, 720, "crack"], [650, 830, "rock"], [500, 930, "crack"], [350, 1020, "rock"],
    [480, 1130, "lantern"],
    [800, 1150, "lantern"],
  ].map(([x, y, kind]) => ({ x, y, kind })),
  top: 12,
};
export function start(from = 0) {
  const h = level.holds, side = from === 0 ? 1 : from;
  return {
    time: 0, rope: 150, lit: from, falls: 0, won: false,
    wear: h.map(() => 0), gone: h.map(() => 0),
    p: [{ x: h[from].x, y: h[from].y, vx: 0, vy: 0, on: from }, { x: h[side].x, y: h[side].y - (side === from ? 0 : 0), vx: 0, vy: 0, on: side }],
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
  // Arms are only so strong: nobody can pull in a partner who whirls around them.
  const pivot = a.on !== null ? a : b, away = pivot === a ? b : a;
  if (reel > 0 && away.on === null && (away.vx * away.vx + away.vy * away.vy) / s.rope > ARMS) reel = 0;
  const before = s.rope;
  s.rope = Math.max(Math.min(SHORT, s.rope), Math.min(LONG, s.rope - reel * REEL * DT));
  s.p.forEach((q, i) => {
    if (q.on !== null) { q.vx = q.vy = 0; return; }
    q.vy -= G * DT;
    q.vx += input[i].lean * LEAN * DT;
  });
  for (const q of s.p) if (q.on === null) { q.x += q.vx * DT; q.y += q.vy * DT; }
  const dx = b.x - a.x, dy = b.y - a.y, far = Math.sqrt(dx * dx + dy * dy);
  const wa = a.on === null ? 1 : 0, wb = b.on === null ? 1 : 0;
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
      if (q.not === k && (q.x - h.x) ** 2 + (q.y - h.y) ** 2 < (REACH * 1.6) ** 2) continue;
      if ((q.x - h.x) ** 2 + (q.y - h.y) ** 2 < (o.on === k ? HAND * HAND : REACH * REACH)) {
        q.on = k; q.x = h.x; q.y = h.y; q.vx = q.vy = 0; q.not = null;
        if (h.kind === "lantern" && k > s.lit) s.lit = k;
        break;
      }
    }
  });
  s.p.forEach((q) => { if (q.on !== null) q.not = q.on; });
  if (s.p.every((q) => q.on === level.top)) s.won = true;
  const floor = holds[s.lit].y - 520;
  if (a.on === null && b.on === null && a.y < floor + 120 && b.y < floor + 120) { const f = s.falls + 1, t = s.time, lit = s.lit; Object.assign(s, start(lit)); s.falls = f; s.time = t; }
}
