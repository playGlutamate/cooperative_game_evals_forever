"use strict";
// All pictures are drawn here by code: 16x16 tiles for blocks, creatures and icons. Original work, no files.

const TILE = 16;

const ramp = (stops) => (v) => {
  const t = clamp(v) * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(t));
  return mix3(stops[i], stops[i + 1], Math.round((t - i) * 2) / 2);
};
const hex = (text) => [1, 3, 5].map((i) => parseInt(text.slice(i, i + 2), 16));
const ramps = (...colours) => ramp(colours.map(hex));

const RAMP = {
  stone: ramps("#4f4f5c", "#686a74", "#83868c", "#a3a5a3"),
  dirt: ramps("#3c2c3c", "#553c45", "#6e4d4d", "#886258"),
  grass: ramps("#3f6f4a", "#5c9150", "#82ab54", "#b0c766"),
  sand: ramps("#cfa974", "#e0c188", "#edd5a0", "#f7e6bd"),
  bark: ramps("#3b2630", "#57383a", "#744d42", "#93664d"),
  wood: ramps("#8a5a3c", "#a9744a", "#c48f5c", "#dbad76"),
  leaf: ramps("#27523a", "#3c743c", "#5f9640", "#93b94e"),
  root: ramps("#241d38", "#352b4d", "#4a3d63", "#66567d"),
  blight: ramps("#23122b", "#3a1a3f", "#5a2350", "#7d2f60"),
  petal: ramps("#a8406c", "#c9628c", "#de86a6", "#efb0c4"),
  heart: ramps("#70524a", "#8f6b58", "#ad8768", "#caa683"),
  cloth: ramps("#1d5a63", "#257480", "#2f909a", "#4fb0b0"),
};

const fbm = (x, y, seed, cells = 4) =>
  noise2((x * cells) / TILE, (y * cells) / TILE, cells, seed) * 0.6 +
  noise2((x * cells * 2) / TILE, (y * cells * 2) / TILE, cells * 2, seed + 7) * 0.4;
const grain = (x, y, seed) => hash2(x, y, seed);

// Distance to the closest and second closest of a few points that repeat across the tile's edges.
function cobbles(x, y, seed, count = 7) {
  let near = 99, next = 99, which = 0;
  for (let i = 0; i < count; i++) {
    for (const ox of [-TILE, 0, TILE]) for (const oy of [-TILE, 0, TILE]) {
      const d = Math.hypot(x - hash2(i, 1, seed) * TILE + ox, (y - hash2(i, 2, seed) * TILE + oy) * 1.15);
      if (d < near) { next = near; near = d; which = i; } else if (d < next) next = d;
    }
  }
  return { edge: next - near, near, which };
}

const plainStone = (x, y, s = 1) => {
  const { edge, which } = cobbles(x, y, s + 40, 5);
  return RAMP.stone(0.25 + fbm(x, y, s) * 0.55 + hash2(which, s) * 0.12 - (edge < 0.7 ? 0.2 : 0) + grain(x, y, s) * 0.1);
};
// Soil in soft layers, laced with pale threads of root: everything here grows from the tree.
const plainDirt = (x, y) => {
  const thread = [[3, 1.5, 5], [11, 2.1, 6]].some(([at, sway, long], i) => Math.abs(((x - at - Math.sin(((y + i * 5) * Math.PI * 2) / TILE) * sway) % TILE + TILE) % TILE) < 0.75 && (y + i * 3) % 16 > 15 - long * 2);
  if (thread) return mix3([176, 140, 118], [138, 102, 92], grain(x, y, 13));
  const layer = Math.sin(((y + fbm(x, 0, 14) * 5) * Math.PI * 4) / TILE);
  return RAMP.dirt(0.42 + layer * 0.16 + fbm(x, y, 11) * 0.3 + grain(x, y, 12) * 0.1 - 0.1);
};
const plainPlanks = (x, y) => {
  const row = Math.floor(y / 4), end = x === [3, 12, 7, 14][row], seam = y % 4 === 3;
  return RAMP.wood((seam ? 0.12 : end ? 0.3 : 0.45) + noise2(x / 5, row * 3 + (y % 4) * 0.8, 1 << 20, row) * 0.5 + (y % 4 === 0 ? 0.12 : 0));
};
const oreIn = (gem, glow = 0) => (x, y) => {
  const lump = cobbles(x, y, hashText(gem.join()), 4), size = 2.5;
  if (lump.near > size) return lump.near < size + 0.9 ? RAMP.stone(0) : plainStone(x, y);
  const shine = clamp(1 - lump.near / size + (lump.which % 2) * 0.2 + grain(x, y, 5) * 0.2);
  return [...mix3(hex(gem[0]), hex(gem[1]), Math.round(shine * 3) / 3), 255, glow * shine * 255];
};
const veins = (base, gem, glow, seed) => (x, y) => {
  const v = Math.abs(fbm(x, y, seed, 4) - 0.5);
  if (v < 0.035) return [...hex(gem), 255, glow];
  return base(fbm(x, y, seed + 3) * 0.75 + grain(x, y, seed) * 0.2 - (v < 0.09 ? 0.2 : 0));
};
const clumps = (colours, seed, holes) => (x, y) => {
  const c = cobbles(x, y, seed, 11);
  if (holes && c.edge < 0.55 && grain(x, y, seed) < 0.75) return [...colours(0.1), 0];
  return colours(0.92 - c.near * 0.21 + grain(x, y, seed + 1) * 0.14 + (hash2(c.which, seed) - 0.5) * 0.25);
};

const flowerIn = (inner, outer) => (x, y) => {
  const d = Math.hypot(x - 7.5, y - 5.5);
  if (d < 1.3) return [236, 192, 84];
  if (d < 3.7 + Math.cos(Math.atan2(y - 5.5, x - 7.5) * 5) * 0.8) return mix3(inner, outer, d / 4);
  const leaf = Math.abs(x - 7.5 - Math.sin(y) * 0.4) < 0.8 || (Math.abs(y - 12 + Math.abs(x - 7.5) * 0.6) < 0.8 && Math.abs(x - 7.5) < 4);
  return y > 7 && leaf ? RAMP.grass(0.45) : [110, 160, 90, 0];
};

// A round spray of overlapping leaves. Three of them crossed make a crown without hard corners.
const spray = (colours, seed) => (x, y) => {
  const dx = x - 7.5, dy = y - 7.5, rim = 7.6 - noise2(Math.atan2(dy, dx) * 2.4 + 9, 1, 1 << 20, seed) * 2.6;
  const leaf = cobbles(x, y, seed, 15), far = Math.hypot(dx, dy);
  if (far > rim || (leaf.edge < 0.45 && far > 3.5)) return [...colours(0.35), 0];
  return colours(0.5 - (dy / 8) * 0.3 + (hash2(leaf.which, seed) - 0.5) * 0.5 - leaf.near * 0.08);
};

// Tiles return [r, g, b, alpha = 255, glow = 0]. y runs down.
const PAINT = {
  stone: (x, y) => plainStone(x, y),
  bedstone: (x, y) => RAMP.root(cobbles(x, y, 3).edge < 0.8 ? 0 : fbm(x, y, 4) * 0.6),
  dirt: plainDirt,
  grass_top: (x, y) => { const c = cobbles(x, y, 21, 14); return RAMP.grass(0.88 - c.near * 0.17 + (hash2(c.which, 21) - 0.5) * 0.45 - (c.edge < 0.5 ? 0.18 : 0) + grain(x, y, 22) * 0.08); },
  grass_side: (x, y) => (y < 2 ? RAMP.grass(0.85 - y * 0.25 + grain(x, y, 23) * 0.15) : y === 2 ? [62, 78, 66] : plainDirt(x, y)),
  sand: (x, y) => RAMP.sand(0.45 + Math.sin((y + noise2(x / 4, y / 4, 4) * 5) * 0.8) * 0.18 + grain(x, y, 31) * 0.35),
  snow: (x, y) => mix3([205, 220, 240], [250, 252, 255], fbm(x, y, 36) + 0.2),
  cobble: (x, y) => {
    const c = cobbles(x, y, 37, 8);
    return RAMP.stone(c.edge < 0.9 ? 0 : 0.45 + hash2(c.which, 8) * 0.4 - c.near * 0.06 + grain(x, y, 38) * 0.12);
  },
  log_side: (x, y) => {
    const wave = x + Math.round(noise2(x / 3, y / 5, 1 << 20, 41) * 1.6), groove = wave % 4 === 0;
    return RAMP.bark((groove ? 0.02 : 0.38) + noise2(wave, y / 3.2, 1 << 20, 42) * 0.5 + (wave % 4 === 1 ? 0.15 : 0));
  },
  log_top: (x, y) => {
    const r = Math.max(Math.abs(x - 7.5), Math.abs(y - 7.5)) * 0.6 + Math.hypot(x - 7.5, y - 7.5) * 0.4;
    return r > 6.6 ? RAMP.bark(0.4 + grain(x, y, 2) * 0.3) : RAMP.wood(Math.floor(r) % 2 ? 0.45 : 0.85);
  },
  leaves: clumps(RAMP.leaf, 51, true),
  leaf_spray: spray(RAMP.leaf, 151),
  amber_spray: spray(ramps("#8a4a24", "#b8692a", "#dc9236", "#f4c35c"), 157),
  blossom_spray: spray(RAMP.petal, 153),
  amber_leaves: clumps(ramps("#8a4a24", "#b8692a", "#dc9236", "#f4c35c"), 57, true),
  pale_side: (x, y) => { const mark = noise2(x / 4, y / 1.3, 1 << 20, 43) > 0.8; return mark ? [84, 74, 84] : mix3([184, 176, 170], [232, 226, 214], noise2(x / 1.5, y / 5, 1 << 20, 44)); },
  pale_top: (x, y) => mix3(PAINT.log_top(x, y), [235, 220, 200], 0.45),
  blossom: clumps(RAMP.petal, 53, true),
  plank: plainPlanks,
  bench_top: (x, y) => {
    if (x === 0 || y === 0 || x === 15 || y === 15) return RAMP.bark(0.25);
    if (x === 5 || x === 10 || y === 5 || y === 10) return RAMP.wood(0.1);
    return RAMP.wood(0.65 + grain(x, y, 61) * 0.35);
  },
  bench_side: (x, y) => {
    if (y < 3) return RAMP.wood(0.9 - y * 0.15);
    if (x < 2 || x > 13) return RAMP.bark(0.6);
    const saw = y > 5 && y < 9 && x > 2 && x < 9 && x - 2 > (y - 5) * 0.8;
    const hammer = (x === 11 && y > 5) || (y > 4 && y < 7 && x > 9 && x < 13);
    return saw ? [190, 200, 208] : hammer ? [92, 74, 82] : RAMP.wood(0.2 + grain(x, y, 62) * 0.2);
  },
  furnace_front: (x, y) => {
    const arch = Math.hypot(x - 7.5, (y - 11) * 0.9);
    if (y > 5 && y < 14 && arch < 5) {
      const heat = clamp((y - 6) / 8 + (grain(x, y, 64) - 0.5) * 0.7);
      return [...mix3([90, 20, 20], [255, 200, 90], heat), 255, 90 + heat * 165];
    }
    return arch < 6.2 && y > 4 && y < 15 ? RAMP.stone(0) : PAINT.cobble(x, y);
  },
  torch: (x, y) => (y < 4 ? [255, 214, 120, 255, 255] : RAMP.wood(0.2 + (x % 3) * 0.2)),
  coal_ore: oreIn(["#17161f", "#3b3a4a"]),
  iron_ore: oreIn(["#b46a4c", "#ffd2ab"]),
  rootrock: veins(RAMP.root, "#57708a", 0, 71),
  deeprock: (x, y) => { const c = cobbles(x, y, 83, 5); return mix3([38, 36, 52], [78, 74, 98], c.edge < 0.8 ? 0 : 0.3 + hash2(c.which, 83) * 0.4 + grain(x, y, 83) * 0.3); },
  moss: (x, y) => mix3([34, 84, 84], [92, 168, 132], Math.round((fbm(x, y, 85) * 0.7 + grain(x, y, 86) * 0.4) * 4) / 4),
  moss_side: (x, y) => (y < 3 ? PAINT.moss(x, y) : PAINT.rootrock(x, y)),
  snow_side: (x, y) => (y < 4 ? PAINT.snow(x, y) : plainDirt(x, y)),
  root_top: (x, y) => mix3(PAINT.log_top(x, y), [90, 70, 120], 0.4),
  root: (x, y) => mix3(PAINT.log_side(x, y), [70, 52, 96], 0.45),
  heartroot: veins(ramps("#5a2a3c", "#8d4744", "#c4744c", "#f2ac66"), "#ffe7a0", 190, 76),
  // Sick soil: ashen, cracked, with a faint rot in the cracks.
  blight: (x, y) => { const c = cobbles(x, y, 73, 6); return c.edge < 0.8 ? [52, 38, 46, 255, 4] : mix3([78, 72, 72], [128, 119, 112], fbm(x, y, 73) + grain(x, y, 74) * 0.2 - 0.1); },
  blight_side: (x, y) => (y < 2 ? PAINT.blight(x, y) : plainDirt(x, y)),
  heartwood: veins(RAMP.heart, "#ffd98a", 75, 75),
  heartwood_top: (x, y) => [...mix3(PAINT.log_top(x, y), [255, 190, 110], 0.35), 255, 30],
  // A sick growth: swollen blisters that shine from within.
  gall: (x, y) => { const c = cobbles(x, y, 82, 7), v = clamp(1 - c.near / 5); return [...mix3([84, 72, 30], [246, 255, 128], v), 255, v * v * 200]; },
  ember: (x, y) => { const v = fbm(x, y, 81, 3); return [...mix3([222, 92, 26], [255, 214, 96], Math.round(v * 5) / 5), 255, 70 + v * 75]; },
  unknown: (x, y) => RAMP.stone(fbm(x, y, 91)),
  // Plants: empty except for the plant.
  tall_grass: (x, y) => {
    const root = Math.floor(x / 2.3), top = 3 + hash2(root, 1, 3) * 9, lean = ((15 - y) / 15) * (hash2(root, 2) - 0.5) * 5;
    const near = Math.abs(((x - lean) % 2.3 + 2.3) % 2.3 - 1.1);
    return y > top && near < 0.8 ? RAMP.grass(1.05 - (y - top) / 14) : [90, 160, 70, 0];
  },
  flower_blue: flowerIn([172, 166, 210], [112, 112, 214]),
  flower_red: flowerIn([214, 112, 92], [196, 54, 74]),
  sapling: (x, y) => {
    if (Math.abs(x - 7.5 - Math.sin(y * 0.6) * 0.9) < 0.9 && y > 5) return RAMP.wood(0.3 + (x % 2) * 0.3);
    for (const [cx, cy, r] of [[7.5, 3.5, 3], [3.8, 7, 2.5], [11.6, 6.4, 2.7]]) {
      if (Math.hypot(x - cx, (y - cy) * 1.3) < r) return [...mix3([92, 190, 92], [168, 208, 96], clamp((cy + 2 - y) / 4)), 255, 12];
    }
    return [120, 200, 100, 0];
  },
  glowcap: (x, y) => {
    for (const [cx, cy, r] of [[5, 6, 4.4], [11.5, 9.5, 3.2]]) {
      const d = Math.hypot(x - cx, (y - cy) * 1.5);
      if (d < r && y <= cy + 1) return [...mix3([60, 205, 205], [214, 255, 236], clamp(1 - d / r)), 255, 130];
      if (Math.abs(x - cx) < 0.9 && y > cy) return [176, 214, 214, 255, 60];
    }
    return [70, 190, 190, 0];
  },
  berry_bush: (x, y) => (cobbles(x, y, 88, 5).near < 1.5 ? [214, 48, 78, 255, 10] : clumps(RAMP.leaf, 52, true)(x, y)),
  bare_bush: (x, y) => clumps(RAMP.leaf, 52, true)(x, y).map((v, i) => (i < 3 ? v * 0.85 : v)),
  // Cloth, bark and faces for bodies. White parts are tinted by the model.
  plain: (x, y) => { const v = 232 + grain(x, y, 95) * 23; return [v, v, v]; },
  weave: (x, y) => { const v = 205 + ((x + y) % 4 < 2 ? 22 : 0) + grain(x, y, 96) * 28 - (y > 13 ? 40 : 0); return [v, v, v]; },
  bark: (x, y) => { const c = PAINT.log_side(x, y); return c.map((v) => v * 1.45); },
  blade: (x, y) => { const v = x > 6 && x < 9 ? 255 : 200 + grain(x, y, 97) * 20; return [v, v, v]; },
  keeper_face: (x, y) => {
    const hood = x < 2 || x > 13 || y < 3 || (y < 5 && (x < 4 || x > 11));
    if (hood) return RAMP.cloth(0.45 + grain(x, y, 98) * 0.4);
    const eye = (x === 4 || x === 5 || x === 10 || x === 11) && y > 6 && y < 11;
    if (eye) return y === 7 && (x === 4 || x === 10) ? [255, 255, 255] : [46, 32, 54];
    if ((x < 5 || x > 10) && (y === 11 || y === 12)) return [240, 150, 120];
    if (y === 12 && x > 6 && x < 9) return [150, 84, 78];
    return mix3([236, 184, 146], [250, 208, 170], 1 - y / 16);
  },
  husk_face: (x, y) => {
    const slit = Math.abs(y - 7 - Math.abs(x - 7.5) * -0.35) < 1.2 && Math.abs(x - 7.5) > 1.5 && Math.abs(x - 7.5) < 5.5;
    if (slit) return [255, 176, 60, 255, 255];
    const mouth = y > 10 && y < 14 && Math.abs(x - 7.5) < 4 && (x + y) % 2 === 0;
    return mouth ? [20, 10, 20] : PAINT.bark(x, y);
  },
  rootling_face: (x, y) => {
    const eye = [[4, 7], [11, 7]].some(([a, b]) => Math.hypot(x - a, y - b) < 1.9);
    if (eye) return [255, 90, 120, 255, 200];
    return y > 10 && (x + (y > 11 ? 1 : 0)) % 3 === 0 ? [230, 214, 190] : PAINT.bark(x, y);
  },
  puff_face: (x, y) => {
    const eye = (x === 4 || x === 11) && y > 7 && y < 10, beak = Math.abs(x - 7.5) < 1.6 && y > 8 && y < 11;
    return eye ? [40, 30, 44] : beak ? [240, 160, 80] : (x === 2 || x === 13) && y === 10 ? [244, 160, 150] : PAINT.fluff(x, y);
  },
  fluff: (x, y) => { const v = 214 + clumps(ramps("#000000", "#ffffff"), 59, false)(x, y)[0] * 0.16; return [v, v * 0.97, v * 0.92]; },
  shell: (x, y) => { const v = 120 + ((y % 5) / 4) * 90 + grain(x, y, 60) * 30 - (y % 5 === 0 ? 50 : 0); return [v, v * 0.95, v]; },
  gullet: (x, y) => {
    const d = Math.hypot(x - 7.5, y - 7.5), a = Math.atan2(y - 7.5, x - 7.5);
    if (d > 7.2) return [90, 60, 84];
    if (d > 4 && Math.cos(a * 9) > 0.3 + (7 - d) * 0.2) return [240, 226, 200];
    return [...mix3([255, 214, 120], [150, 20, 60], clamp(d / 6)), 255, clamp(1 - d / 7) * 190];
  },
  armour: (x, y) => { const v = x === 0 || y === 0 ? 255 : x === 15 || y === 15 ? 150 : 215 + grain(x, y, 94) * 15; return [v, v * 0.98, v * 0.95]; },
};

const LAYERS = Object.keys(PAINT);
const layerOf = (name) => LAYERS.indexOf(name);
const cube = (side, top = side, bottom = top, more = {}) => ({ shape: "cube", side, top, bottom, opaque: true, ...more });
const plant = (tile, more = {}) => ({ shape: "cross", side: tile, sway: true, ...more });

const WARM = [15, 12, 7], TEAL = [3, 10, 10], PINK = [6, 2, 4], AMBER = [13, 8, 3], HEART = [13, 9, 4];
const leafy = { opaque: false, leafy: true, sway: true };
const BLOCKS = {
  air: { shape: "none" }, water: { shape: "water" },
  bedstone: cube("bedstone"), stone: cube("stone"), dirt: cube("dirt"), sand: cube("sand"), snow: cube("snow_side", "snow", "dirt"),
  grass: cube("grass_side", "grass_top", "dirt", { vary: true, tufts: true }), moss: cube("moss_side", "moss", "rootrock"),
  log: cube("log_side", "log_top"), pale_log: cube("pale_side", "pale_top"),
  leaves: cube("leaves", "leaves", "leaves", { ...leafy, vary: true, spray: "leaf_spray" }), amber_leaves: cube("amber_leaves", "amber_leaves", "amber_leaves", { ...leafy, vary: true, spray: "amber_spray" }),
  blossom: cube("blossom", "blossom", "blossom", { ...leafy, spray: "blossom_spray", light: [3, 2, 2] }),
  plank: cube("plank"), workbench: cube("bench_side", "bench_top", "plank"), furnace: cube("furnace_front", "cobble", "cobble", { light: [12, 9, 5] }),
  coal_ore: cube("coal_ore"), iron_ore: cube("iron_ore"), deeprock: cube("deeprock"), rootrock: cube("rootrock"),
  root: cube("root", "root_top"), heartroot: cube("heartroot", "heartroot", "heartroot", { light: HEART }),
  heartwood: cube("heartwood", "heartwood_top", "heartwood_top", { light: [8, 7, 4] }), blight: cube("blight_side", "blight", "dirt"),
  gall: cube("gall", "gall", "gall", { light: [13, 13, 4] }), ember: cube("ember", "ember", "ember", { light: AMBER }),
  torch: { shape: "torch", side: "torch", light: WARM },
  sapling: plant("sapling", { light: [2, 3, 1] }), tall_grass: plant("tall_grass", { vary: true }),
  flower_red: plant("flower_red"), flower_blue: plant("flower_blue"), glowcap: plant("glowcap", { light: TEAL, sway: false }),
  berry_bush: cube("berry_bush", "berry_bush", "berry_bush", { ...leafy, spray: "leaf_spray" }), bare_bush: cube("bare_bush", "bare_bush", "bare_bush", { ...leafy, spray: "leaf_spray" }),
};

// A block this file has never heard of still gets a fitting look from its name, and a colour of its own.
function blockLook(name) {
  if (BLOCKS[name]) return BLOCKS[name];
  const has = (...words) => words.some((w) => name.includes(w));
  if (has("water")) return BLOCKS.water;
  if (has("torch", "lamp", "lantern")) return BLOCKS.torch;
  if (has("ore")) return has("coal") ? BLOCKS.coal_ore : BLOCKS.iron_ore;
  if (has("blossom", "petal")) return BLOCKS.blossom;
  if (has("leaves", "leaf")) return BLOCKS.leaves;
  if (has("log", "trunk", "wood")) return BLOCKS.log;
  if (has("plank", "door")) return BLOCKS.plank;
  if (has("root")) return BLOCKS.rootrock;
  if (has("flower", "crop", "plant")) return BLOCKS.flower_blue;
  if (has("bush")) return BLOCKS.berry_bush;
  return cube("unknown");
}

// Two pictures per tile: its colour, and how much it glows.
function paintTiles() {
  const colour = new Uint8Array(LAYERS.length * TILE * TILE * 4), glow = new Uint8Array(LAYERS.length * TILE * TILE);
  LAYERS.forEach((name, layer) => {
    for (let y = 0; y < TILE; y++) for (let x = 0; x < TILE; x++) {
      const [r, g, b, a = 255, e = 0] = PAINT[name](x, y), at = layer * TILE * TILE + y * TILE + x;
      colour.set([r, g, b, a].map((v) => clamp(Math.round(v), 0, 255)), at * 4);
      glow[at] = clamp(Math.round(e), 0, 255);
    }
  });
  return { colour, glow };
}

// Icons for the bag, drawn pixel by pixel on the same 16x16 grid, with a dark outline added at the end.
// Blocks show a small cube. Every item of the game has an entry here; a test compares the names.
const METAL = { wood: ["#8a5a3c", "#c48f5c", "#e4bd85"], stone: ["#5d6070", "#8d929c", "#bcc0c4"], iron: ["#a97f6c", "#e6cdbb", "#fff4ea"] };
const metalOf = (name) => METAL[Object.keys(METAL).find((m) => name.startsWith(m))] ?? METAL.wood;
const handle = (p) => p.line(3, 13, 11, 5, "#6d4632", "#a9744a");
const pickIcon = (p, m) => { handle(p); p.dots(m[1], [5, 3], [6, 2], [7, 2], [8, 2], [9, 3], [10, 3], [11, 4], [12, 5], [12, 6], [13, 7], [13, 8], [13, 9], [12, 10]); p.dots(m[0], [6, 3], [7, 3], [8, 3], [12, 7], [12, 8]); p.dots(m[2], [10, 4], [11, 5]); };
const axeIcon = (p, m) => { handle(p); p.fill(m[1], [7, 2, 4, 5], [6, 3, 5, 4]); p.dots(m[2], [6, 3], [6, 4], [6, 5], [6, 6]); p.dots(m[0], [10, 6], [9, 6], [10, 5]); };
const swordIcon = (p, m) => { p.line(5, 10, 13, 2, m[0], m[2]); p.line(6, 10, 13, 3, m[1], m[1]); p.line(2, 13, 4, 11, "#6d4632", "#a9744a"); p.dots("#ffcf70", [3, 8], [4, 9], [5, 10], [6, 11], [7, 12]); };
const lumpIcon = (dark, mid, light) => (p) => { p.fill(mid, [5, 4, 6, 8], [4, 5, 8, 6]); p.dots(dark, [5, 11], [6, 11], [7, 11], [8, 11], [9, 11], [11, 9], [11, 10], [10, 10], [10, 11]); p.dots(light, [6, 5], [7, 5], [5, 6], [6, 6], [5, 7]); };
const meatIcon = (dark, mid, light) => (p) => { p.line(10, 10, 13, 13, "#f3e6d2", "#fff8ea"); p.dots("#fff8ea", [13, 12], [12, 13]); p.fill(mid, [3, 4, 8, 6], [4, 3, 6, 8]); p.dots(dark, [9, 9], [8, 10], [10, 8], [7, 10], [10, 7]); p.dots(light, [5, 4], [6, 4], [4, 5], [5, 5], [4, 6]); };
const ITEMS = {
  wood_pick: pickIcon, stone_pick: pickIcon, iron_pick: pickIcon, wood_axe: axeIcon, stone_axe: axeIcon, stone_sword: swordIcon, iron_sword: swordIcon,
  coal: lumpIcon("#17161f", "#34333f", "#6b6a80"),
  ingot: (p, m = METAL.iron) => { p.fill(m[1], [4, 6, 8, 2], [3, 8, 10, 2], [2, 10, 12, 2]); p.fill(m[2], [5, 6, 7, 2]); p.fill(m[0], [2, 11, 12, 1]); },
  meat: meatIcon("#a83f4c", "#dc6a70", "#f6aaa4"), cooked_meat: meatIcon("#5f3226", "#94552f", "#cc8a4c"),
  berry: (p) => { for (const [x, y] of [[4, 8], [9, 9], [6, 4]]) { p.fill("#d8385c", [x, y, 4, 4]); p.dots("#ff9aa8", [x + 1, y + 1]); p.dots("#97203f", [x + 3, y + 3], [x + 2, y + 3]); } p.dots("#82ab54", [9, 3], [10, 2], [11, 2], [10, 3]); },
  iron_helm: (p, m) => { p.fill(m[1], [4, 3, 8, 6], [3, 5, 10, 7]); p.fill("#2b2036", [6, 8, 4, 4]); p.fill(m[2], [5, 4, 3, 2]); p.dots(m[0], [12, 10], [12, 11], [3, 11], [11, 11]); p.dots("#82ab54", [7, 2], [8, 1], [9, 1]); },
  iron_plate: (p, m) => { p.fill(m[1], [2, 3, 4, 4], [10, 3, 4, 4], [4, 5, 8, 8]); p.fill(m[2], [5, 6, 2, 4], [3, 4, 2, 1]); p.fill(m[0], [4, 12, 8, 1], [11, 8, 1, 4]); p.dots("#ffcf70", [8, 7], [8, 9]); },
  iron_boots: (p, m) => { for (const x of [2, 9]) { p.fill(m[1], [x, 4, 4, 8], [x, 9, 6, 4]); p.fill(m[2], [x + 1, 5, 1, 5]); p.fill(m[0], [x, 12, 6, 1]); } },
  heartseed: (p) => { p.fill("#ff7fae", [5, 5, 6, 7], [6, 4, 4, 9]); p.dots("#ffd9e6", [6, 6], [7, 5], [6, 7]); p.dots("#c23a72", [10, 10], [9, 11], [8, 12], [10, 9]); p.dots("#b9ea7c", [8, 3], [9, 2], [10, 2], [7, 2]); },
  torch: (p) => { p.line(7, 14, 7, 7, "#6d4632", "#a9744a"); p.line(8, 14, 8, 7, "#8a5a3c", "#8a5a3c"); p.fill("#ff9a3c", [6, 3, 4, 4], [7, 2, 2, 5]); p.fill("#ffe9a0", [7, 4, 2, 3]); },
};
function drawIcon(canvas, name, tiles) {
  canvas.width = canvas.height = 32;
  const g = canvas.getContext("2d");
  if (ITEMS[name]) {
    const small = document.createElement("canvas"); small.width = small.height = TILE;
    const s = small.getContext("2d"), dot = (x, y, c) => { s.fillStyle = c; s.fillRect(x, y, 1, 1); };
    const pen = {
      dots: (c, ...all) => all.forEach(([x, y]) => dot(x, y, c)),
      fill: (c, ...all) => { s.fillStyle = c; all.forEach((r) => s.fillRect(...r)); },
      line: (x0, y0, x1, y1, dark, light) => { const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)); for (let i = 0; i <= n; i++) { const x = Math.round(mix(x0, x1, i / n)), y = Math.round(mix(y0, y1, i / n)); dot(x, y, light); if (x0 !== x1 && y0 !== y1) dot(x, y + 1, dark); } },
    };
    ITEMS[name](pen, metalOf(name));
    g.imageSmoothingEnabled = false;
    s.globalCompositeOperation = "source-over";
    const edge = document.createElement("canvas"); edge.width = edge.height = TILE;
    const e = edge.getContext("2d");
    for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) e.drawImage(small, x, y);
    e.globalCompositeOperation = "source-in"; e.fillStyle = "#1d1428"; e.fillRect(0, 0, TILE, TILE);
    g.drawImage(edge, 0, 0, 32, 32); g.drawImage(small, 0, 0, 32, 32);
    return;
  }
  const look = blockLook(name);
  const tile = (layer) => {
    const c = document.createElement("canvas"); c.width = c.height = TILE;
    const at = layerOf(layer) * TILE * TILE * 4;
    c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(tiles.colour.slice(at, at + TILE * TILE * 4)), TILE, TILE), 0, 0);
    return c;
  };
  g.imageSmoothingEnabled = false;
  if (look.shape !== "cube") { g.drawImage(tile(look.side ?? "unknown"), 2, 2, 28, 28); return; }
  const face = (layer, a, b, c, d, e, f, dark) => {
    g.setTransform(a, b, c, d, e, f); g.drawImage(tile(layer), 0, 0);
    g.fillStyle = `rgba(20,10,40,${dark})`; g.fillRect(0, 0, 16, 16);
  };
  face(look.top, 0.81, 0.41, -0.81, 0.41, 16, 3, 0);
  face(look.side, 0.81, 0.41, 0, 0.81, 3, 9.5, 0.16);
  face(look.side, 0.81, -0.41, 0, 0.81, 16, 16, 0.36);
}
