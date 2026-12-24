"use strict";
// The blocks of one moment: what they look like, how light spreads through them, and the triangles to draw.
// Below the film's world hangs a rocky underside. It is decoration and exists only in the pictures.

const UNDER = 22;
const CHUNK = 16;
const FLAG = { sway: 1, vary: 2, late: 4, cutout: 8, still: 16 };

// Each face: normal, the two directions along it, and the corner where both start. u x v = normal.
const FACES = [
  { n: [1, 0, 0], u: [0, 0, -1], v: [0, 1, 0], o: [1, 0, 1] },
  { n: [-1, 0, 0], u: [0, 0, 1], v: [0, 1, 0], o: [0, 0, 0] },
  { n: [0, 1, 0], u: [1, 0, 0], v: [0, 0, -1], o: [0, 1, 1] },
  { n: [0, -1, 0], u: [1, 0, 0], v: [0, 0, 1], o: [0, 0, 0] },
  { n: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0], o: [0, 0, 1] },
  { n: [0, 0, -1], u: [-1, 0, 0], v: [0, 1, 0], o: [1, 0, 0] },
];
const CORNERS = [[0, 0], [1, 0], [1, 1], [0, 1]];

// Grows as needed; vertices are 12 bytes: position and layer as int16, then normal, uv, shade and flags as bytes.
class Quads {
  constructor() { this.capacity = 2048; this.count = 0; this.#allocate(); }
  #allocate(old) {
    this.buffer = new ArrayBuffer(this.capacity * 48);
    if (old) new Uint8Array(this.buffer).set(new Uint8Array(old));
    this.shorts = new Int16Array(this.buffer);
    this.bytes = new Uint8Array(this.buffer);
  }
  vertex(corner, x, y, z, layer, normal, u, v, shade, flags) {
    if (this.count === this.capacity) { this.capacity *= 2; this.#allocate(this.buffer); }
    const at = (this.count * 4 + corner) * 6, b = at * 2 + 8;
    this.shorts[at] = Math.round(x * 16); this.shorts[at + 1] = Math.round(y * 16); this.shorts[at + 2] = Math.round(z * 16);
    this.shorts[at + 3] = layer;
    this.bytes[b] = normal | (shade << 4); this.bytes[b + 1] = Math.round(u * 16); this.bytes[b + 2] = Math.round(v * 16);
    this.bytes[b + 3] = flags;
  }
  append(other) {
    while (this.capacity < this.count + other.count) { this.capacity *= 2; this.#allocate(this.buffer); }
    this.bytes.set(other.data(), this.count * 48);
    this.count += other.count;
  }
  data() { return new Uint8Array(this.buffer, 0, this.count * 48); }
}

class World {
  constructor(film) {
    this.film = film;
    [this.X, this.Y, this.Z] = film.size;
    this.looks = film.palette.map(blockLook);
    this.names = film.palette.slice();
    this.extra = {};
    for (const name of ["air", "deeprock", "rootrock", "root"]) {
      let id = this.names.indexOf(name);
      if (id < 0) { id = this.names.length; this.names.push(name); this.looks.push(BLOCKS[name]); }
      this.extra[name] = id;
    }
    this.opaque = Uint8Array.from(this.looks, (l) => (l.opaque ? 1 : 0));
    this.shape = this.looks.map((l) => l.shape);
    this.layers = this.looks.map((l) => [l.side, l.side, l.top, l.bottom, l.side, l.side].map((n) => Math.max(0, layerOf(n))));
    this.dim = Uint8Array.from(this.looks, (l) => (l.shape === "water" ? 2 : l.leafy ? 1 : 0));
    // The volume has a border of one empty cell on every side, so no lookup needs a bounds check.
    this.W = this.X + 2; this.H = this.Y + UNDER + 2; this.D = this.Z + 2;
    this.sx = 1; this.sz = this.W; this.sy = this.W * this.D;
    this.cells = new Uint8Array(this.W * this.H * this.D);
    this.shown = this.cells; // the same, minus whatever a cutaway hides
    this.slice = null;
    this.sky = new Uint8Array(this.cells.length);
    this.glow = [0, 1, 2].map(() => new Uint8Array(this.cells.length));
    this.lightA = new Uint8Array(this.cells.length * 4);
    this.lightB = new Uint8Array(this.cells.length);
    this.queue = new Int32Array(this.cells.length * 2);
    this.across = Math.ceil(this.X / CHUNK); this.deep = Math.ceil(this.Z / CHUNK);
    this.dirty = new Set();
    this.#hangUnderside();
  }

  at(x, y, z) { return (y + UNDER + 1) * this.sy + (z + 1) * this.sz + x + 1; }

  get(x, y, z) {
    if (x < 0 || z < 0 || x >= this.X || z >= this.Z || y < -UNDER || y >= this.Y) return this.extra.air;
    return this.cells[this.at(x, y, z)];
  }

  solid(x, y, z) { return this.opaque[this.get(Math.floor(x), Math.floor(y), Math.floor(z))] === 1; }

  #hangUnderside() {
    this.cells.fill(this.extra.air);
    const { X, Z } = this, seed = this.film.json.seed | 0;
    for (let z = 0; z < Z; z++) for (let x = 0; x < X; x++) {
      const edge = Math.max(Math.abs((x + 0.5) / X - 0.5), Math.abs((z + 0.5) / Z - 0.5)) * 2;
      const round = Math.hypot((x + 0.5) / X - 0.5, (z + 0.5) / Z - 0.5) * 2;
      const rough = noise2(x / 7, z / 7, 1 << 20, seed) * 0.65 + noise2(x / 2.6, z / 2.6, 1 << 20, seed + 1) * 0.35;
      const deep = Math.min(UNDER - 2, (1 - mix(edge, round, 0.65)) * 21 + rough * 11 - 3.5);
      for (let y = 1; y <= deep; y++) {
        const strand = y > deep - 3 && hash2(x, z, seed) < 0.12;
        this.cells[this.at(x, -y, z)] = strand ? this.extra.root : rough + hash2(x, z, y) * 0.3 > 0.66 ? this.extra.deeprock : this.extra.rootrock;
      }
    }
  }

  // Another world of the same game, in the place of this one: the same size and the same blocks to choose from.
  become(film) {
    this.film = film;
    this.cutAway(null);
    this.#hangUnderside();
    this.load(film.start);
  }

  load(blocks) {
    const { X, Y, Z } = this;
    for (let y = 0; y < Y; y++) for (let z = 0; z < Z; z++) {
      const from = (y * Z + z) * X;
      this.cells.set(blocks.subarray(from, from + X), this.at(0, y, z));
    }
    for (let i = 0; i < this.across * this.deep; i++) this.dirty.add(i);
    this.stale = true;
  }

  set(x, y, z, id) {
    const i = this.at(x, y, z);
    if (this.cells[i] === id) return;
    this.cells[i] = id;
    if (this.slice && !this.#hidden(x, z)) this.shown[i] = id;
    this.stale = true;
    // Corner shading reaches one block over, so a change at a chunk's rim also touches its neighbour.
    for (const dx of [-1, 1]) for (const dz of [-1, 1]) {
      const cx = Math.floor((x + dx) / CHUNK), cz = Math.floor((z + dz) / CHUNK);
      if (cx >= 0 && cz >= 0 && cx < this.across && cz < this.deep) this.dirty.add(cz * this.across + cx);
    }
  }

  // Which way the open side of a cutaway looks, and where it lies.
  get sawn() { const { slice } = this; return slice ? [slice.axis === 0 ? slice.side : 0, 0, slice.axis === 0 ? 0 : slice.side, slice.at + (slice.side > 0 ? 1 : 0)] : [0, 0, 0, 0]; }

  #hidden(x, z) { const { axis, side, at } = this.slice; return ((axis === 0 ? x : z) - at) * side > 0; }

  // Whether a place lies in the half that is taken away.
  isCutAway([x, , z]) { return this.slice !== null && this.#hidden(Math.floor(x), Math.floor(z)); }

  // Opens the island like a doll's house: hides every block beyond one plane. Light still comes from the whole
  // world, so a cave stays dark and a torch lights only what it reaches. `null` closes it.
  cutAway(slice) {
    if (slice?.axis === this.slice?.axis && slice?.side === this.slice?.side && slice?.at === this.slice?.at) return;
    this.slice = slice;
    this.shown = this.cells;
    if (slice) {
      this.shown = this.cells.slice();
      for (let z = 0; z < this.Z; z++) for (let x = 0; x < this.X; x++) {
        if (this.#hidden(x, z)) for (let i = this.at(x, -UNDER, z); i < this.at(x, this.Y, z); i += this.sy) this.shown[i] = this.extra.air;
      }
    }
    for (let i = 0; i < this.across * this.deep; i++) this.dirty.add(i);
  }

  // Light spreads one level less per block: once for the open sky, once for each colour of lamps.
  relight() {
    this.stale = false;
    this.#spreadSky();
    this.#spreadLamps();
    const { cells, sky, glow: [r, g, b], lightA, lightB, opaque } = this;
    for (let i = 0, j = 0; i < cells.length; i++, j += 4) {
      if (opaque[cells[i]]) { lightA[j] = lightA[j + 1] = lightA[j + 2] = lightA[j + 3] = lightB[i] = 0; continue; }
      lightA[j] = r[i] * 17; lightA[j + 1] = g[i] * 17; lightA[j + 2] = b[i] * 17; lightA[j + 3] = 255;
      lightB[i] = sky[i] * 17;
    }
  }

  #spreadSky() {
    const { cells, sky, opaque, dim, W, H, D, sy, sz, queue } = this;
    const top = (H - 1) * sy;
    sky.fill(0);
    for (let z = 0; z < D; z++) for (let x = 0; x < W; x++) {
      const border = x === 0 || z === 0 || x === W - 1 || z === D - 1;
      let level = 15;
      for (let i = top + z * sz + x; i >= 0 && level > 0; i -= sy) {
        const id = cells[i];
        if (opaque[id] && !border) break;
        level -= dim[id];
        if (level > 0) sky[i] = level;
      }
    }
    let head = 0, tail = 0;
    for (let y = 1; y < H - 1; y++) for (let z = 1; z < D - 1; z++) {
      for (let i = y * sy + z * sz + 1, end = i + W - 2; i < end; i++) {
        if (sky[i] || opaque[cells[i]]) continue;
        // Start only from lit cells that touch an unlit one.
        for (const n of [i - 1, i + 1, i - sz, i + sz]) if (sky[n] > 1) queue[tail++] = n;
      }
    }
    this.#flood(sky, head, tail);
  }

  #flood(field, head, tail) {
    const { cells, opaque, sy, sz, W, H, D, queue } = this, limit = queue.length;
    while (head !== tail) {
      const i = queue[head++]; if (head === limit) head = 0;
      const next = field[i] - 1;
      if (next < 1) continue;
      const x = i % sz, z = ((i / sz) | 0) % D, y = (i / sy) | 0;
      for (let side = 0; side < 6; side++) {
        let n;
        if (side === 0) { if (x === W - 1) continue; n = i + 1; } else if (side === 1) { if (x === 0) continue; n = i - 1; }
        else if (side === 2) { if (z === D - 1) continue; n = i + sz; } else if (side === 3) { if (z === 0) continue; n = i - sz; }
        else if (side === 4) { if (y === H - 1) continue; n = i + sy; } else { if (y === 0) continue; n = i - sy; }
        if (field[n] >= next || opaque[cells[n]]) continue;
        field[n] = next;
        queue[tail++] = n; if (tail === limit) tail = 0;
      }
    }
  }

  #spreadLamps() {
    const { cells, looks, queue } = this;
    const lamps = [];
    const lit = looks.map((l) => (l.light ? 1 : 0));
    this.torches = [];
    for (let i = 0; i < cells.length; i++) {
      if (!lit[cells[i]]) continue;
      lamps.push(i);
      if (this.shape[cells[i]] === "torch") {
        this.torches.push([(i % this.sz) - 1, ((i / this.sy) | 0) - UNDER - 1, (((i / this.sz) | 0) % this.D) - 1]);
      }
    }
    this.glow.forEach((field, c) => {
      field.fill(0);
      // Brightest first keeps the flood from walking the same cells again.
      const order = lamps.filter((i) => looks[cells[i]].light[c] > 0);
      order.sort((a, b) => looks[cells[b]].light[c] - looks[cells[a]].light[c]);
      let tail = 0;
      for (const i of order) { field[i] = looks[cells[i]].light[c]; queue[tail++] = i; }
      this.#flood(field, 0, tail);
    });
  }

  mesh(chunk) {
    // Leaves and plants are flat sheets seen from both sides. They come in three parts, one after the other, so
    // that a chunk far away can stop early: what must always show, what only matters nearby, and late flowers.
    const solid = new Quads(), water = new Quads(), sheets = new Quads(), near = new Quads(), late = new Quads();
    const x0 = (chunk % this.across) * CHUNK, z0 = Math.floor(chunk / this.across) * CHUNK;
    const { shown: cells, opaque, shape, looks, layers } = this;
    const offsets = FACES.map(({ n }) => n[0] + n[1] * this.sy + n[2] * this.sz);
    for (let y = -UNDER; y < this.Y; y++) for (let z = z0; z < Math.min(this.Z, z0 + CHUNK); z++) {
      for (let x = x0; x < Math.min(this.X, x0 + CHUNK); x++) {
        const i = this.at(x, y, z), id = cells[i], kind = shape[id];
        if (kind === "none") continue;
        if (kind === "cube") {
          const look = looks[id], cutout = !opaque[id];
          const flags = (look.vary ? FLAG.vary : 0) | (cutout ? FLAG.cutout : 0) | (look.sway ? FLAG.sway : 0);
          let open = 0;
          for (let f = 0; f < 6; f++) {
            const other = cells[i + offsets[f]];
            if (opaque[other] || (cutout && other === id)) continue;
            open++;
            this.#face(solid, x, y, z, i, f, layers[id][f], flags);
          }
          if (look.spray && open) this.#spray(sheets, near, x, y, z, layerOf(look.spray), flags);
          if (look.tufts && !opaque[cells[i + this.sy]] && shape[cells[i + this.sy]] === "none") this.#lawn(near, late, x, y + 1, z);
        } else if (kind === "cross") {
          const flags = FLAG.cutout | (looks[id].sway ? FLAG.sway : 0) | (looks[id].vary ? FLAG.vary : 0);
          this.#tuft(sheets, x, y, z, layers[id][0], flags, 1, -0.02);
        } else if (kind === "torch") this.#torch(solid, x, y, z, layers[id][0]);
        else if (kind === "water") this.#water(water, x, y, z, i, id, offsets);
      }
    }
    const parts = [sheets.count, near.count, late.count];
    sheets.append(near); sheets.append(late);
    return { solid, water, sheets, parts };
  }

  #face(out, x, y, z, i, f, layer, flags) {
    const { n, u, v, o } = FACES[f], { shown: cells, opaque, sy, sz } = this;
    const step = (d) => d[0] + d[1] * sy + d[2] * sz;
    const front = i + step(n), du = step(u), dv = step(v), dark = (j) => opaque[cells[j]];
    const shade = CORNERS.map(([a, b]) => {
      const p = a ? du : -du, q = b ? dv : -dv, s1 = dark(front + p), s2 = dark(front + q);
      return s1 && s2 ? 0 : 3 - s1 - s2 - dark(front + p + q);
    });
    // Splitting along the brighter diagonal keeps the corner shading round.
    const turn = shade[0] + shade[2] < shade[1] + shade[3] ? 1 : 0;
    for (let c = 0; c < 4; c++) {
      const k = (c + turn) % 4, [a, b] = CORNERS[k];
      out.vertex(c, x + o[0] + u[0] * a + v[0] * b, y + o[1] + u[1] * a + v[1] * b, z + o[2] + u[2] * a + v[2] * b,
        layer, f, a, 1 - b, shade[k], flags);
    }
    out.count++;
  }

  // Two crossing sheets.
  #tuft(out, x, y, z, layer, flags, size, sink, wander = 0, height = size) {
    const cx = x + 0.5 + (hash2(x, z, 5) - 0.5) * wander, cz = z + 0.5 + (hash2(x, z, 6) - 0.5) * wander;
    const h = size / 2 * 0.98;
    for (const [dx, dz] of [[h, h], [h, -h]]) {
      CORNERS.forEach(([a, b], c) => {
        const s = a * 2 - 1;
        out.vertex(c, cx + dx * s, y + sink + b * height, cz + dz * s, layer, 2, a, 1 - b, 3, b ? flags : flags & ~FLAG.sway);
      });
      out.count++;
    }
  }

  // Three round sprays per outer leaf block, each turned its own way, hide the cube beneath.
  #spray(first, rest, x, y, z, layer, flags) {
    const c = [x + 0.5, y + 0.5, z + 0.5], spin = hash2(x * 7 + y, z, 31) * Math.PI;
    for (let k = 0; k < 3; k++) {
      const a = spin + (k * Math.PI) / 3 * 2, tilt = 0.35 + hash2(x + k, z + y * 3, 32) * 0.5, size = 0.98 + hash2(x, z + k, y) * 0.22;
      const u = [Math.cos(a), 0, Math.sin(a)], v = [-Math.sin(a) * Math.sin(tilt), Math.cos(tilt), Math.cos(a) * Math.sin(tilt)];
      const out = k ? rest : first;
      CORNERS.forEach(([p, q], i) => {
        const s = (p * 2 - 1) * size, t = (q * 2 - 1) * size;
        out.vertex(i, c[0] + u[0] * s + v[0] * t, c[1] + v[1] * t, c[2] + u[2] * s + v[2] * t, layer, 2, p, 1 - q, q ? 3 : 2, flags);
      });
      out.count++;
    }
  }

  // Grass blades on open lawns, and flowers that stay folded until the tree blooms. Only decoration.
  #lawn(near, late, x, y, z) {
    const roll = hash2(x, z, 17);
    if (roll < 0.34) this.#tuft(near, x, y, z, layerOf("tall_grass"), FLAG.cutout | FLAG.sway | FLAG.vary, 0.9, -0.03, 0.3, 0.3 + roll * 1.2);
    else if (roll > 0.62) this.#tuft(late, x, y, z, layerOf(hash2(x, z, 18) < 0.5 ? "flower_blue" : "flower_red"), FLAG.cutout | FLAG.sway | FLAG.late, 0.6, -0.02, 0.4, 0.6);
  }

  #torch(out, x, y, z, layer) {
    const lo = 7 / 16, hi = 9 / 16;
    FACES.forEach(({ u, v, o }, f) => {
      const tall = f === 2 || f === 3;
      CORNERS.forEach(([a, b], c) => {
        const p = [0, 1, 2].map((k) => o[k] + u[k] * a + v[k] * b);
        out.vertex(c, x + mix(lo, hi, p[0]), y + p[1] * 0.62, z + mix(lo, hi, p[2]), layer, f, mix(lo, hi, a),
          tall ? mix(0.05, 0.2, b) : 1 - b, 3, FLAG.still);
      });
      out.count++;
    });
  }

  #water(out, x, y, z, i, id, offsets) {
    const above = this.shown[i + this.sy] === id, top = above ? 1 : 14 / 16;
    FACES.forEach(({ u, v, o }, f) => {
      const other = this.shown[i + offsets[f]];
      if (other === id || (this.opaque[other] && f !== 2) || f === 3) return;
      CORNERS.forEach(([a, b], c) => {
        const p = [0, 1, 2].map((k) => o[k] + u[k] * a + v[k] * b);
        out.vertex(c, x + p[0], y + p[1] * top, z + p[2], 0, f, a, 1 - b, 3, 0);
      });
      out.count++;
    });
  }

  blocksView(p) { return this.shape[this.get(Math.floor(p[0]), Math.floor(p[1]), Math.floor(p[2]))] === "cube"; }

  // How far a ray gets before it meets a block or leaves.
  reach(from, to, throughLeaves = false) {
    const d = sub3(to, from), far = len3(d), steps = Math.ceil(far / 0.2);
    for (let s = 1; s <= steps; s++) {
      const p = add3(from, d, s / steps);
      if (throughLeaves ? this.solid(p[0], p[1], p[2]) : this.blocksView(p)) return ((s - 1) / steps) * far;
    }
    return far;
  }
}
