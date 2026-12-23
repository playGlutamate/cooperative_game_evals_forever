// What the page works out itself: the start of a flight while you aim, and how close a finished one came.
// The numbers that count come from the server. This is `physics.py` in short, good enough for a preview.
const DT = 1 / 120;

export function place(body, seconds) {
  const o = body.orbit;
  if (!o) return [body.x, body.y];
  const turn = (o.phase + 360 * seconds / o.period) * Math.PI / 180;
  return [o.x + o.radius * Math.cos(turn), o.y - o.radius * Math.sin(turn)];
}

export function preview(level, aim, seconds) {
  const turn = aim.angle * Math.PI / 180, speed = 100 + 3 * aim.power;
  let [x, y] = level.start, vx = speed * Math.cos(turn), vy = -speed * Math.sin(turn);
  const path = [[x, y]];
  for (let step = 0; step < seconds / DT; step++) {
    for (const body of level.bodies) {
      const [bx, by] = place(body, step * DT), dx = bx - x, dy = by - y, d = Math.hypot(dx, dy);
      if (d < body.radius) return path;
      vx += DT * body.mass * dx / d ** 3;
      vy += DT * body.mass * dy / d ** 3;
    }
    x += DT * vx;
    y += DT * vy;
    path.push([x, y]);
  }
  return path;
}

// The nearest that a flight came to a ring it did not thread: how far outside, at which step, and which ring.
export function nearMiss(level, flight) {
  const done = new Set(flight.rings.map(([number]) => number));
  let best = null;
  level.rings.forEach(([rx, ry, radius], ring) => {
    if (done.has(ring)) return;
    flight.path.forEach(([x, y], step) => {
      const miss = Math.hypot(rx - x, ry - y) - radius;
      if (!best || miss < best.miss) best = { miss, step, ring };
    });
  });
  return best;
}
