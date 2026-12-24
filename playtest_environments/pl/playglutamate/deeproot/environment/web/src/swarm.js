"use strict";
// Every life that a round learns from is a light in one world, seen from the side as if the ground were glass.
// The ways are recorded. A light moves at a steady pace, and goes out where its life ended.

const PACE_OF_LIFE = 420; // steps in a second
// What ended a life, in few colours. The words are the page's.
const ENDS = {
  hunger: ["hunger", "#ffb35c"], time: ["time", "#9fb4e8"], blight: ["blight", "#c77dff"], gnaw: ["the worm", "#ff6fae"], husk: ["husks", "#ff7a5c"], ember: ["embers", "#ff7a5c"], rootling: ["rootlings", "#ff7a5c"], fall: ["a fall", "#ff7a5c"],
  none: ["nothing new", "#8fa0c8"], won: ["a bloom", "#ff9ed0"],
};
const endOf = ({ by, had }) => (had.includes(NINE.length - 1) ? "won" : by ?? "none");

class Swarm {
  constructor(canvas, tiles, calm) {
    Object.assign(this, { canvas, tiles, calm, lives: [], kept: new Set(), age: 0 });
    this.lamp = this.#lamp(); new ResizeObserver(() => { this.back = null; this.draw(); }).observe(canvas);
  }

  #lamp() { const c = Object.assign(document.createElement("canvas"), { width: 48, height: 48 }), g = c.getContext("2d"), p = g.createRadialGradient(24, 24, 0, 24, 24, 24); p.addColorStop(0, "#fffbe0"); p.addColorStop(0.16, "#ffe28ae0"); p.addColorStop(0.45, "#ffb44a40"); p.addColorStop(1, "#ffb44a00"); g.fillStyle = p; g.fillRect(0, 0, 48, 48); return c; }

  // A new round, in another world. `world` is what the server tells about it, or null until it has.
  begin(round) { Object.assign(this, { round, lives: [], kept: new Set(), world: null, back: null }); }
  enter(world) { this.world = world; this.back = null; this.draw(); }
  add(id, life, at_once) { this.lives.push({ id, ...life, age: at_once || this.calm ? life.steps / PACE_OF_LIFE + 1 : 0 }); }
  // The best of the round. While it lasts they go their ways once more, in gold.
  keep(ids) { this.kept = new Set(ids); }
  best(id) { this.kept.add(id); }
  #again(l) { return this.calm || this.rest || !this.over(l) ? -1 : ((l.age * PACE_OF_LIFE - l.steps) / 1.5) % (l.steps + 400); }

  get busy() { return this.lives.some((l) => l.age * PACE_OF_LIFE < l.steps + 300) || (!this.calm && !this.rest && this.kept.size > 0); }
  get alight() { return this.lives.filter((l) => l.age * PACE_OF_LIFE < l.steps).length; }
  over(l) { return l.age * PACE_OF_LIFE >= l.steps; }

  advance(dt) { for (const l of this.lives) l.age += dt; }

  #colour(name) {
    this.means ??= new Map();
    if (!this.means.has(name)) {
      const at = layerOf(blockLook(name).side) * TILE * TILE * 4, all = at >= 0 ? this.tiles.colour.slice(at, at + TILE * TILE * 4) : [], sum = [0, 0, 0]; let n = 0;
      for (let i = 0; i < all.length; i += 4) if (all[i + 3] > 40) { for (const k of [0, 1, 2]) sum[k] += all[i + k]; n++; }
      this.means.set(name, n ? sum.map((v) => v / n) : [90, 84, 104]);
    }
    return this.means.get(name);
  }

  // The whole island, and beside it room for the counts.
  #place(wide, high) {
    const room = wide > 480 ? 142 : 104, side = Math.min((wide - room - 8) / 64, high / 43), left = Math.max(8, (wide - room - 64 * side) / 2), low = high - Math.max(0, (high - 43 * side) * 0.5);
    return { side, left, low, spot: ([x, y]) => [left + (x + 0.5) * side, low - (y + 0.7) * side] };
  }

  #backdrop(wide, high, ratio) {
    const c = Object.assign(document.createElement("canvas"), { width: Math.round(wide * ratio), height: Math.round(high * ratio) }), g = c.getContext("2d"), { world } = this;
    g.scale(ratio, ratio);
    const { side, left, low } = this.#place(wide, high), sky = g.createLinearGradient(0, 0, 0, low - 22 * side);
    for (const [at, colour] of [[0, "#17163a"], [0.6, "#3b3268"], [1, "#6f4f7c"]]) sky.addColorStop(at, colour);
    g.fillStyle = sky; g.fillRect(0, 0, wide, high);
    g.fillStyle = "#fff7ec"; for (let k = 0; k < 60; k++) { g.globalAlpha = 0.15 + 0.4 * hash2(k, 3); g.fillRect(hash2(k, 1) * wide, hash2(k, 2) * high * 0.6, 1.6, 1.6); } g.globalAlpha = 1;
    if (!world) return c;
    const [X, Y, Z] = world.size;
    for (let y = 0; y < Y; y++) for (let x = 0; x < X; x++) {
      const at = y * X + x, name = world.palette[world.blocks[at]], open = world.open[at] / Z, under = y <= world.high[x], root = y < 14;
      if (open === 1 && !under) continue;
      const [r, green, b] = open === 1 ? [20, 16, 34] : this.#colour(name), n = 0.9 + 0.2 * hash2(x, y, 4), hollow = under ? open : 0;
      // The more open the ground is there, the darker, and the Rootworld has its own light.
      const cave = root ? [16, 74, 74] : [22, 18, 38], shade = (v, k) => Math.round(mix(v * n * (under ? 0.62 : 0.9), cave[k], Math.min(1, hollow * 1.05)));
      g.globalAlpha = under ? 1 : Math.min(1, (1 - open) * 3.2);
      g.fillStyle = `rgb(${shade(r, 0)},${shade(green, 1)},${shade(b, 2)})`; g.fillRect(left + x * side, low - (y + 1) * side, side + 0.6, side + 0.6);
    }
    g.globalAlpha = 1;
    return c;
  }

  // Where a life is after `step` steps.
  #at(l, step) {
    const n = Math.min(l.path.length - 1, Math.floor(step / l.every)), from = l.path[n], to = l.path[n + 1] ?? l.end, long = n === l.path.length - 1 ? Math.max(1, l.steps - n * l.every) : l.every;
    return from.map((v, k) => mix(v, to[k], clamp((step - n * l.every) / long)));
  }

  draw() {
    const { canvas } = this, wide = canvas.clientWidth, high = canvas.clientHeight, ratio = Math.min(2, devicePixelRatio || 1);
    if (!wide || !high) return;
    if (!this.back) { this.back = this.#backdrop(wide, high, ratio); canvas.width = this.back.width; canvas.height = this.back.height; }
    const g = canvas.getContext("2d"), { side, spot } = this.#place(wide, high), small = Math.max(2, side * 0.32);
    g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(this.back, 0, 0); g.setTransform(ratio, 0, 0, ratio, 0, 0);
    if (!this.world) return;
    const all = this.kept.size > 0;
    for (const l of this.lives) if (this.over(l)) {
      const [x, y] = spot(l.end), since = l.age - l.steps / PACE_OF_LIFE, best = all && this.kept.has(l.id), colour = ENDS[endOf(l)]?.[1] ?? "#ff7a5c";
      g.globalAlpha = best ? 1 : all ? 0.4 : 0.85; g.fillStyle = best ? "#ffd45e" : colour;
      const r = best ? small * 1.5 : small; g.beginPath(); g.moveTo(x, y - r * 1.3); g.lineTo(x + r, y); g.lineTo(x, y + r * 1.3); g.lineTo(x - r, y); g.fill();
      if (since < 0.6) { g.globalAlpha = 1 - since / 0.6; g.strokeStyle = colour; g.lineWidth = 2; g.beginPath(); g.arc(x, y, small + since * side * 4, 0, 7); g.stroke(); }
    }
    g.globalAlpha = 1; g.globalCompositeOperation = "lighter"; g.lineCap = "round"; g.lineWidth = Math.max(1, side * 0.16);
    for (const l of this.lives) {
      const step = l.age * PACE_OF_LIFE, best = all && this.kept.has(l.id);
      if (best) {
        const [x, y] = spot(l.end), r = side * 1.5, again = this.#again(l); g.drawImage(this.lamp, x - r, y - r, r * 2, r * 2);
        // Where nothing moves, the whole way is there at once.
        if (again < 0 && this.over(l)) { g.strokeStyle = "rgba(255,212,94,.2)"; g.beginPath(); for (let step = 0; step < l.steps; step += l.every) g.lineTo(...spot(this.#at(l, step))); g.lineTo(...spot(l.end)); g.stroke(); }
        if (again >= 0 && again < l.steps + 700) {
          g.strokeStyle = "rgba(255,212,94,.5)"; g.beginPath(); for (let step = Math.max(0, again - 700); step < Math.min(again, l.steps); step += l.every) g.lineTo(...spot(this.#at(l, step))); g.lineTo(...spot(this.#at(l, Math.min(again, l.steps)))); g.stroke();
          if (again < l.steps) { const [u, v] = spot(this.#at(l, again)); g.drawImage(this.lamp, u - r * 1.2, v - r * 1.2, r * 2.4, r * 2.4); }
        }
      }
      if (this.over(l)) continue;
      // The last stretch of the way glows on behind it.
      for (let k = 0; k < 5; k++) { const a = step - k * 60, b = step - (k + 1) * 60; if (b < 0) break; g.strokeStyle = `rgba(255,200,110,${0.34 - k * 0.065})`; g.beginPath(); g.moveTo(...spot(this.#at(l, a))); g.lineTo(...spot(this.#at(l, b))); g.stroke(); }
      const [x, y] = spot(this.#at(l, step)), r = side * 1.5; g.drawImage(this.lamp, x - r, y - r, r * 2, r * 2);
    }
    g.globalCompositeOperation = "source-over";
  }
}
