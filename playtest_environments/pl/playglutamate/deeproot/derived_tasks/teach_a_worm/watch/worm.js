"use strict";
// Draws a worm that lives in the soil of the Rootworld. Where it is, how it bends and what it has eaten come from a
// recorded life, `{ limp, steps: [{ body, food, eaten }] }`; light, soil and crumbs are decoration.

const Worm = (() => {
  const CHUNK = 8, GRAIN = 16, SIDE = CHUNK * GRAIN; // a chunk of soil in units of the world, and its pixels
  const THICK = [0.46, 0.5, 0.47, 0.44, 0.4, 0.34, 0.2]; // half the width of the body at the seven ends of its pieces
  const mix = (a, b, t) => a + (b - a) * t, clamp01 = (v) => Math.max(0, Math.min(1, v));
  const dice = (x, y, k = 0) => { const n = Math.sin(x * 127.1 + y * 311.7 + k * 74.7) * 43758.5453; return n - Math.floor(n); };
  const smooth = (x, y, k) => { const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, f = (t) => t * t * (3 - 2 * t); return mix(mix(dice(i, j, k), dice(i + 1, j, k), f(u)), mix(dice(i, j + 1, k), dice(i + 1, j + 1, k), f(u)), f(v)); };
  const sheet = (w, h) => Object.assign(document.createElement("canvas"), { width: w, height: h });
  const ink = (list, n) => `rgb(${list[n]})`;
  const MOSS = [[24, 84, 78], [28, 96, 86], [34, 110, 95], [21, 73, 72], [43, 126, 104]], ROCK = [[46, 36, 84], [55, 43, 98], [38, 30, 72], [66, 52, 112]];

  // What grows at a place is the same for ever, so that crawling can be told from wriggling.
  function growing(i, j) {
    const n = dice(i, j, 3);
    return n < 0.012 ? "pool" : n < 0.11 ? "fern" : n < 0.26 ? "pebble" : "";
  }

  const soils = new Map();
  function soil(cx, cy) {
    const key = `${cx},${cy}`;
    if (soils.has(key)) return soils.get(key);
    const c = sheet(SIDE, SIDE), g = c.getContext("2d");
    for (let py = 0; py < SIDE; py += 2) for (let px = 0; px < SIDE; px += 2) {
      const x = cx * CHUNK + px / GRAIN, y = cy * CHUNK + py / GRAIN, high = smooth(x / 3.4, y / 3.4, 1) * 0.7 + smooth(x / 1.3, y / 1.3, 2) * 0.3, n = dice(px + cx * SIDE, py + cy * SIDE, 5);
      const rock = high > 0.66, edge = high > 0.63 && !rock;
      g.fillStyle = edge ? "rgb(17,56,60)" : rock ? ink(ROCK, Math.floor(n * 4)) : ink(MOSS, Math.floor(n * 4.12)); g.fillRect(px, py, 2, 2);
    }
    for (let i = 0; i < CHUNK; i++) for (let j = 0; j < CHUNK; j++) {
      const what = growing(cx * CHUNK + i, cy * CHUNK + j), x = Math.floor((i + 0.2 + dice(i, j, 6) * 0.6) * GRAIN / 2) * 2, y = Math.floor((j + 0.2 + dice(i, j, 7) * 0.6) * GRAIN / 2) * 2;
      if (what === "fern") { g.fillStyle = "#d9fff2"; for (const [a, b] of [[2, 0], [-2, 0], [0, 2], [0, -2], [4, 2], [-4, 2], [4, -2], [-4, -2], [0, 4], [0, -4]]) g.fillRect(x + a, y + b, 2, 2); g.fillStyle = "#7fe3cf"; g.fillRect(x, y, 2, 2); }
      if (what === "pebble") { g.fillStyle = "#5b5478"; g.fillRect(x - 2, y - 2, 6, 4); g.fillStyle = "#8b83a8"; g.fillRect(x - 2, y - 2, 4, 2); g.fillStyle = "#14333a"; g.fillRect(x - 2, y + 2, 6, 2); }
      if (what === "pool") { for (const [far, colour] of [[11, "#7a4a2c"], [9, "#c9822f"], [6, "#eeb04a"]]) for (let a = -12; a <= 12; a += 2) for (let b = -10; b <= 10; b += 2) if (Math.hypot(a, b * 1.3) + dice(a + x, b + y, 8) * 4 < far) { g.fillStyle = colour; g.fillRect(x + a, y + b, 2, 2); } }
    }
    if (soils.size > 160) soils.clear();
    soils.set(key, c);
    return c;
  }

  function ball(light, middle, dark) {
    const c = sheet(64, 64), g = c.getContext("2d"), paint = g.createRadialGradient(24, 20, 2, 32, 32, 31);
    paint.addColorStop(0, light); paint.addColorStop(0.45, middle); paint.addColorStop(0.9, dark); paint.addColorStop(1, dark);
    g.fillStyle = paint; g.beginPath(); g.arc(32, 32, 31, 0, 7); g.fill();
    return c;
  }
  let balls;

  // The straight pieces with their corners rounded a little, as a row of [x, y, thickness, piece].
  function flesh(body) {
    let row = body.map(([x, y], n) => [x, y, THICK[n], n]);
    for (let k = 0; k < 2; k++) row = row.flatMap((p, n) => { const q = row[n + 1]; if (!q) return [p]; const at = (t) => p.map((v, i) => mix(v, q[i], t)); return n === 0 ? [p, at(0.75)] : n === row.length - 2 ? [at(0.25), q] : [at(0.25), at(0.75)]; });
    const out = [row[0]];
    let since = 0;
    for (let n = 1; n < row.length; n++) {
      const p = row[n - 1], q = row[n], far = Math.hypot(q[0] - p[0], q[1] - p[1]);
      for (let s = 0.09 - since; s < far; s += 0.09) { out.push(p.map((v, i) => mix(v, q[i], s / far))); since = far - s; }
      if (far + since < 0.09) since += far;
    }
    return out;
  }

  class Burrow {
    // `scale`: screen pixels for one unit of the world, if the picture is 640 wide. `fixed`: a canvas that keeps its size, for a video.
    constructor(canvas, { scale = 33, fixed = false } = {}) { this.canvas = canvas; this.fixed = fixed; this.g = canvas.getContext("2d"); this.scale = scale; this.dark = sheet(1, 1); this.trails = new Map(); this.told = -1; }

    show(life) { this.life = life; this.trails.clear(); this.told = -1; this.eye = null; this.meals = life.steps.flatMap((s, n) => (n && s.eaten > life.steps[n - 1].eaten ? [n] : [])); }

    // The body presses the ground down wherever it lies, a little at every step.
    #press(upto) {
      const { steps } = this.life;
      if (upto < this.told) { this.trails.clear(); this.told = -1; }
      while (this.told < upto) {
        const { body } = steps[++this.told], xs = body.map((p) => p[0]), ys = body.map((p) => p[1]);
        for (let cx = Math.floor((Math.min(...xs) - 1) / CHUNK); cx <= Math.floor((Math.max(...xs) + 1) / CHUNK); cx++) for (let cy = Math.floor((Math.min(...ys) - 1) / CHUNK); cy <= Math.floor((Math.max(...ys) + 1) / CHUNK); cy++) {
          const key = `${cx},${cy}`; if (!this.trails.has(key)) this.trails.set(key, sheet(SIDE, SIDE).getContext("2d"));
          const g = this.trails.get(key); g.lineCap = g.lineJoin = "round";
          for (const [wide, colour] of [[1.15, "rgba(120,96,150,.045)"], [0.75, "rgba(26,15,40,.11)"]]) { g.strokeStyle = colour; g.lineWidth = wide * GRAIN; g.beginPath(); for (const [x, y] of body) g.lineTo((x - cx * CHUNK) * GRAIN, (y - cy * CHUNK) * GRAIN); g.stroke(); }
        }
      }
    }

    // `at` may lie between two steps. `dt` is the time since the last picture, or 0 after a jump.
    draw(at, dt = 0, time = 0) {
      const { canvas, g, life } = this, box = this.fixed ? canvas : canvas.getBoundingClientRect(), ratio = this.fixed ? 1 : Math.min(devicePixelRatio || 1, 2), wide = Math.round((box.width || canvas.width) * ratio), high = Math.round((box.height || canvas.height) * ratio);
      if (canvas.width !== wide || canvas.height !== high) { canvas.width = wide; canvas.height = high; }
      const last = life.steps.length - 1, n = Math.min(last, Math.floor(at)), part = Math.min(1, at - n), now = life.steps[n], next = life.steps[Math.min(last, n + 1)];
      const body = now.body.map(([x, y], i) => [mix(x, next.body[i][0], part), mix(y, next.body[i][1], part)]), { food } = now;
      this.#press(n);
      balls ??= { flesh: ball("#fff0ee", "#f08fa6", "#a43a62"), ring: ball("#f3a0b4", "#b9476f", "#5d1a40"), limp: ball("#dcd9ea", "#8f8bab", "#4b4766"), head: ball("#ffe3e6", "#ee8ba1", "#99365c") };
      // The camera keeps the worm in the picture and leans towards the food.
      const goal = [mix(body[2][0], food[0], 0.36), mix(body[2][1], food[1], 0.36)], follow = this.eye && dt ? 1 - Math.exp(-dt * 1.6) : 1;
      this.eye = this.eye ? [mix(this.eye[0], goal[0], follow), mix(this.eye[1], goal[1], follow)] : goal;
      const size = Math.max(this.scale * Math.min(1, 0.55 + wide / ratio / 1400) * ratio, wide / 26), [ex, ey] = this.eye, spot = ([x, y]) => [wide / 2 + (x - ex) * size, high / 2 - (y - ey) * size];

      g.imageSmoothingEnabled = false;
      const reach = [wide / 2 / size, high / 2 / size], lights = [];
      for (let cx = Math.floor((ex - reach[0]) / CHUNK); cx <= Math.floor((ex + reach[0]) / CHUNK); cx++) for (let cy = Math.floor((ey - reach[1]) / CHUNK); cy <= Math.floor((ey + reach[1]) / CHUNK); cy++) {
        // Upwards is more in the world and less on the screen, so a chunk hangs down from its low edge, mirrored.
        const [x, y] = spot([cx * CHUNK, cy * CHUNK]), s = CHUNK * size, trail = this.trails.get(`${cx},${cy}`);
        g.save(); g.translate(Math.round(x), Math.round(y)); g.scale(1, -1); g.drawImage(soil(cx, cy), 0, 0, Math.ceil(s) + 1, Math.ceil(s) + 1); if (trail) g.drawImage(trail.canvas, 0, 0, Math.ceil(s) + 1, Math.ceil(s) + 1); g.restore();
        for (let i = 0; i < CHUNK; i++) for (let j = 0; j < CHUNK; j++) if (growing(cx * CHUNK + i, cy * CHUNK + j) === "pool") lights.push([[cx * CHUNK + i + 0.5, cy * CHUNK + j + 0.5], 2.4, 0.75]);
      }

      const row = flesh(body), [head] = row, neck = row[Math.min(6, row.length - 1)], way = Math.atan2(head[1] - neck[1], head[0] - neck[0]), hungry = Math.hypot(food[0] - head[0], food[1] - head[1]);
      this.#food(spot(food), size, time);
      // Its shadow, then its rings from the tail to the head.
      g.imageSmoothingEnabled = true; g.lineCap = g.lineJoin = "round"; g.strokeStyle = "rgba(8,4,18,.5)"; g.lineWidth = size * 0.86; g.beginPath(); for (const p of row) { const [x, y] = spot(p); g.lineTo(x + size * 0.13, y + size * 0.2); } g.stroke();
      const jaw = 0.35 + 0.45 * clamp01(1 - (hungry - 1) / 3); g.strokeStyle = "#f3dcc0"; g.lineWidth = size * 0.13;
      for (const side of [-1, 1]) { const p = (far, turn) => spot([head[0] + far * Math.cos(way + turn * side), head[1] + far * Math.sin(way + turn * side)]); g.beginPath(); g.moveTo(...p(0.36, 0.6)); g.quadraticCurveTo(...p(0.86, 0.35 + jaw), ...p(0.98, jaw * 0.55)); g.stroke(); }
      for (let k = row.length - 1; k >= 0; k--) {
        const [x, y] = spot(row[k]), limp = life.limp < 5 && Math.abs(row[k][3] - life.limp - 1) < 0.2, ring = k % 6 === 0, r = row[k][2] * size * (ring ? 0.93 : 1 + 0.05 * Math.sin(((k % 6) / 6) * Math.PI));
        g.drawImage(limp ? balls.limp : k < 5 ? balls.head : ring ? balls.ring : balls.flesh, x - r, y - r, r * 2, r * 2);
      }
      // A soft light from above along the back, and a glowing spot on every piece, as the Gnaw has them.
      g.strokeStyle = "rgba(255,236,232,.2)"; g.lineWidth = size * 0.16; g.beginPath(); for (const [x, y, r] of row.slice(4, -4)) { const p = spot([x, y]); g.lineTo(p[0] - r * size * 0.3, p[1] - r * size * 0.38); } g.stroke();
      for (let k = 0; k < 6; k++) { const [x, y] = spot([(body[k][0] + body[k + 1][0]) / 2, (body[k][1] + body[k + 1][1]) / 2]); if (k) { g.fillStyle = "#ffd0f0"; g.beginPath(); g.arc(x, y, size * (0.11 - k * 0.009), 0, 7); g.fill(); this.#glow([x, y], size * 0.42, "rgba(255,120,210,.5)"); } }
      for (const side of [-0.75, 0.75]) { const [x, y] = spot([head[0] + 0.27 * Math.cos(way + side), head[1] + 0.27 * Math.sin(way + side)]); g.fillStyle = "#2a1030"; g.beginPath(); g.arc(x, y, size * 0.13, 0, 7); g.fill(); g.fillStyle = "#fff3a8"; g.beginPath(); g.arc(x, y, size * 0.085, 0, 7); g.fill(); }
      this.#night([...lights, [food, 5.2, 1], [head, 4.2, 0.95], [body[3], 3.6, 0.85], [body[6], 2, 0.45]], spot, size, wide, high);
      this.#glow(spot(food), size * 2.1, `rgba(190,255,110,${0.3 + 0.06 * Math.sin(time * 3)})`);
      for (const [p] of lights) this.#glow(spot(p), size * 1.7, "rgba(255,170,70,.22)");
      // Crumbs of the fruit, for a moment after a bite. Its place is that of the step before.
      const meal = this.meals.findLast((m) => m <= at), since = at - meal;
      if (since < 14) { g.fillStyle = "#dcff9a"; g.globalAlpha = 1 - since / 14; const from = life.steps[meal - 1].food; for (let k = 0; k < 22; k++) { const far = Math.sqrt(since) * (0.25 + dice(k, meal) * 0.5), turn = dice(k, meal, 1) * 7, [x, y] = spot([from[0] + far * Math.cos(turn), from[1] + far * Math.sin(turn)]), s = size * (0.05 + 0.08 * dice(k, meal, 2)); g.fillRect(x - s, y - s, s * 2, s * 2); } g.globalAlpha = 1; }
      this.#hint(spot(food), size, wide, high);
      return now;
    }

    #food([x, y], size, time) {
      const { g } = this, r = size * (0.42 + 0.02 * Math.sin(time * 3)), paint = g.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r);
      g.fillStyle = "rgba(8,4,18,.5)"; g.beginPath(); g.ellipse(x + size * 0.12, y + size * 0.2, r, r * 0.85, 0, 0, 7); g.fill();
      paint.addColorStop(0, "#fbffd6"); paint.addColorStop(0.4, "#c5f56d"); paint.addColorStop(1, "#4d9a3a"); g.fillStyle = paint; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      g.fillStyle = "#3f8f4a"; for (const turn of [-2.2, -1, 0.1]) { g.beginPath(); g.ellipse(x + r * 0.55 * Math.cos(turn), y - r * 0.75 + r * 0.25 * Math.sin(turn), r * 0.42, r * 0.17, turn, 0, 7); g.fill(); }
    }

    // Everything is dark but what is near a light.
    #night(lights, spot, size, wide, high) {
      const { dark } = this, k = 5, w = Math.ceil(wide / k), h = Math.ceil(high / k);
      if (dark.width !== w || dark.height !== h) { dark.width = w; dark.height = h; }
      const g = dark.getContext("2d"); g.globalCompositeOperation = "copy"; g.fillStyle = "rgba(9,6,24,.84)"; g.fillRect(0, 0, w, h); g.globalCompositeOperation = "destination-out";
      for (const [p, far, strong] of lights) { const [x, y] = spot(p).map((v) => v / k), r = (far * size) / k, paint = g.createRadialGradient(x, y, 0, x, y, r); paint.addColorStop(0, `rgba(0,0,0,${strong})`); paint.addColorStop(0.45, `rgba(0,0,0,${strong * 0.62})`); paint.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = paint; g.fillRect(x - r, y - r, r * 2, r * 2); }
      this.g.drawImage(dark, 0, 0, w * k, h * k);
    }

    #glow([x, y], r, colour) { const { g } = this, paint = g.createRadialGradient(x, y, 0, x, y, r); paint.addColorStop(0, colour); paint.addColorStop(1, "rgba(0,0,0,0)"); g.globalCompositeOperation = "lighter"; g.fillStyle = paint; g.fillRect(x - r, y - r, r * 2, r * 2); g.globalCompositeOperation = "source-over"; }

    // Food outside the picture shines at its edge.
    #hint([x, y], size, wide, high) { if (x > 0 && y > 0 && x < wide && y < high) return; this.#glow([Math.max(0, Math.min(wide, x)), Math.max(0, Math.min(high, y))], size * 2, "rgba(190,255,110,.7)"); }
  }
  return { Burrow, sick: (life) => (life.limp === 5 ? "All its joints are well" : `Joint ${life.limp + 1} is limp, the grey one`) };
})();
