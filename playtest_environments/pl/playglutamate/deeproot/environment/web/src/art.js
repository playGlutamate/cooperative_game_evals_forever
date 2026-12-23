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
  dirt: ramps("#4a2f2a", "#66422f", "#805539", "#9c6c48"),
  grass: ramps("#3c6a34", "#558a3a", "#74a644", "#9dc254"),
  sand: ramps("#cfa974", "#e0c188", "#edd5a0", "#f7e6bd"),
  bark: ramps("#3b2630", "#57383a", "#744d42", "#93664d"),
  wood: ramps("#8a5a3c", "#a9744a", "#c48f5c", "#dbad76"),
  leaf: ramps("#27523a", "#3c743c", "#5f9640", "#93b94e"),
  root: ramps("#241d38", "#352b4d", "#4a3d63", "#66567d"),
  blight: ramps("#23122b", "#3a1a3f", "#5a2350", "#7d2f60"),
  petal: ramps("#cf7d9c", "#e59ab6", "#f3bccd", "#fde4ea"),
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
const plainDirt = (x, y) => {
  const pebble = cobbles(x, y, 77, 6);
  if (pebble.near < 1.3) return [148, 126, 112];
  return RAMP.dirt(fbm(x, y, 11) * 0.8 + grain(x, y, 12) * 0.25);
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

// Tiles return [r, g, b, alpha = 255, glow = 0]. y runs down.
const PAINT = {
  stone: (x, y) => plainStone(x, y),
  bedrock: (x, y) => RAMP.root(cobbles(x, y, 3).edge < 0.8 ? 0 : fbm(x, y, 4) * 0.6),
  dirt: plainDirt,
  grass_top: (x, y) => RAMP.grass(0.12 + fbm(x, y, 21) * 0.6 + grain(x, y, 22) * 0.32),
  grass_side: (x, y) => {
    const fringe = 3 + Math.floor(hash2(x, 3, 9) * 3.4);
    if (y < fringe) return RAMP.grass(0.75 - y * 0.12 + grain(x, y, 23) * 0.2);
    return y === fringe ? RAMP.dirt(0) : plainDirt(x, y);
  },
  sand: (x, y) => RAMP.sand(0.45 + Math.sin((y + noise2(x / 4, y / 4, 4) * 5) * 0.8) * 0.18 + grain(x, y, 31) * 0.35),
  gravel: (x, y) => { const c = cobbles(x, y, 33, 12); return RAMP.stone(c.edge < 0.6 ? 0.05 : 0.35 + hash2(c.which, 5) * 0.6); },
  clay: (x, y) => mix3([134, 142, 160], [168, 176, 190], fbm(x, y, 35)),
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
  blossom: clumps(RAMP.petal, 53, true),
  planks: plainPlanks,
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
  chest: (x, y) => {
    if (x === 0 || x === 15 || y === 0 || y === 15 || y === 6) return RAMP.bark(0.2);
    if (Math.abs(x - 7.5) < 2 && y > 4 && y < 9) return [235, 190, 90];
    return plainPlanks(x, y);
  },
  torch: (x, y) => (y < 4 ? [255, 214, 120, 255, 255] : RAMP.wood(0.2 + (x % 3) * 0.2)),
  coal_ore: oreIn(["#17161f", "#3b3a4a"]),
  iron_ore: oreIn(["#b46a4c", "#ffd2ab"]),
  crystal_ore: oreIn(["#1f8fb8", "#b8fff4"], 0.85),
  rootstone: veins(RAMP.root, "#57708a", 0, 71),
  root: (x, y) => mix3(PAINT.log_side(x, y), [70, 52, 96], 0.45),
  blight: veins(RAMP.blight, "#ff4f9a", 170, 73),
  heartwood: veins(RAMP.heart, "#ffd98a", 75, 75),
  heartwood_top: (x, y) => [...mix3(PAINT.log_top(x, y), [255, 190, 110], 0.35), 255, 30],
  sap: (x, y) => { const v = fbm(x, y, 81, 3); return [...mix3([222, 92, 26], [255, 214, 96], Math.round(v * 5) / 5), 255, 70 + v * 75]; },
  unknown: (x, y) => RAMP.stone(fbm(x, y, 91)),
  // Plants: empty except for the plant.
  tall_grass: (x, y) => {
    const root = Math.floor(x / 2.3), top = 3 + hash2(root, 1, 3) * 9, lean = ((15 - y) / 15) * (hash2(root, 2) - 0.5) * 5;
    const near = Math.abs(((x - lean) % 2.3 + 2.3) % 2.3 - 1.1);
    return y > top && near < 0.8 ? RAMP.grass(1.05 - (y - top) / 14) : [90, 160, 70, 0];
  },
  flower: (x, y) => {
    const d = Math.hypot(x - 7.5, y - 5.5);
    if (d < 1.3) return [255, 214, 96];
    if (d < 3.7 + Math.cos(Math.atan2(y - 5.5, x - 7.5) * 5) * 0.8) return mix3([176, 168, 204], [146, 112, 200], d / 4);
    const leaf = Math.abs(x - 7.5 - Math.sin(y) * 0.4) < 0.8 || (Math.abs(y - 12 + Math.abs(x - 7.5) * 0.6) < 0.8 && Math.abs(x - 7.5) < 4);
    return y > 7 && leaf ? RAMP.grass(0.45) : [110, 160, 90, 0];
  },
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
  berry_bush: (x, y) => {
    const d = Math.hypot(x - 7.5, (y - 10) * 1.2);
    if (d > 7 + grain(x, y, 4)) return [60, 120, 70, 0];
    return cobbles(x, y, 88, 6).near < 1.2 ? [226, 60, 84] : clumps(RAMP.leaf, 52, true)(x, y);
  },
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
  mite_face: (x, y) => {
    const eye = [[4, 6], [11, 6], [2, 10], [13, 10]].some(([a, b]) => Math.hypot(x - a, y - b) < 1.6);
    return eye ? [120, 255, 240, 255, 255] : RAMP.root(0.4 + grain(x, y, 99) * 0.5);
  },
  boss_face: (x, y) => {
    const d = Math.hypot(x - 7.5, y - 7.5), lid = Math.abs(y - 7.5) - (6 - Math.abs(x - 7.5) * 0.7);
    if (lid < 0) return d < 1.6 ? [30, 0, 20] : [...mix3([255, 236, 200], [255, 50, 130], clamp((d - 1.6) / 4)), 255, 150];
    return veins(RAMP.blight, "#ff4f9a", 150, 74)(x, y);
  },
  armour: (x, y) => { const v = x === 0 || y === 0 ? 255 : x === 15 || y === 15 ? 150 : 215 + grain(x, y, 94) * 15; return [v, v * 0.98, v * 0.95]; },
};

const LAYERS = Object.keys(PAINT);
const layerOf = (name) => LAYERS.indexOf(name);
const cube = (side, top = side, bottom = top, more = {}) => ({ shape: "cube", side, top, bottom, opaque: true, ...more });
const plant = (tile, more = {}) => ({ shape: "cross", side: tile, sway: true, ...more });

const WARM = [15, 12, 7], TEAL = [3, 11, 11], PINK = [10, 2, 6], AMBER = [13, 8, 3];
const BLOCKS = {
  air: { shape: "none" }, water: { shape: "water" },
  bedrock: cube("bedrock"), stone: cube("stone"), cobble: cube("cobble"), dirt: cube("dirt"),
  grass: cube("grass_side", "grass_top", "dirt", { vary: true, tufts: true }),
  sand: cube("sand"), gravel: cube("gravel"), clay: cube("clay"), snow: cube("snow"),
  log: cube("log_side", "log_top"), planks: cube("planks"), workbench: cube("bench_side", "bench_top", "planks"),
  leaves: cube("leaves", "leaves", "leaves", { opaque: false, leafy: true, vary: true, sway: true }),
  blossom: cube("blossom", "blossom", "blossom", { opaque: false, leafy: true, sway: true, light: [3, 2, 2] }),
  furnace: cube("furnace_front", "cobble", "cobble", { light: [12, 7, 2] }), chest: cube("chest", "planks"),
  door: cube("planks"), torch: { shape: "torch", side: "torch", light: WARM }, lantern: { shape: "torch", side: "torch", light: WARM },
  sapling: plant("sapling", { light: [2, 3, 1] }), tall_grass: plant("tall_grass", { vary: true }), flower: plant("flower"),
  berry_bush: plant("berry_bush"), mushroom: plant("glowcap"), glowcap: plant("glowcap", { light: TEAL, sway: false }),
  ladder: plant("planks", { sway: false }),
  coal_ore: cube("coal_ore"), iron_ore: cube("iron_ore"), crystal_ore: cube("crystal_ore", "crystal_ore", "crystal_ore", { light: [1, 5, 6] }),
  rootstone: cube("rootstone"), root: cube("root", "log_top"), blight: cube("blight", "blight", "blight", { light: PINK }),
  heartwood: cube("heartwood", "heartwood_top", "heartwood_top", { light: [8, 7, 4] }), sap: cube("sap", "sap", "sap", { light: AMBER }),
};

// A block this file has never heard of still gets a fitting look from its name, and a colour of its own.
function blockLook(name) {
  if (BLOCKS[name]) return BLOCKS[name];
  const has = (...words) => words.some((w) => name.includes(w));
  if (has("water")) return BLOCKS.water;
  if (has("torch", "lamp", "lantern")) return BLOCKS.torch;
  if (has("ore")) return has("coal") ? BLOCKS.coal_ore : has("iron") ? BLOCKS.iron_ore : BLOCKS.crystal_ore;
  if (has("blossom", "petal", "bloom")) return BLOCKS.blossom;
  if (has("leaves", "leaf")) return BLOCKS.leaves;
  if (has("log", "trunk", "wood")) return BLOCKS.log;
  if (has("plank", "door")) return BLOCKS.planks;
  if (has("rot", "blight")) return BLOCKS.blight;
  if (has("root")) return BLOCKS.rootstone;
  if (has("mushroom", "cap", "shroom")) return BLOCKS.glowcap;
  if (has("bush", "flower", "crop", "plant")) return BLOCKS.berry_bush;
  if (has("sap", "ember", "magma")) return BLOCKS.sap;
  if (has("bench", "table")) return BLOCKS.workbench;
  if (has("furnace", "forge", "kiln")) return BLOCKS.furnace;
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

// Icons for the bag. Tools are drawn from a handle and a head, blocks as small cubes.
const METAL = { wood: "#c48f5c", stone: "#99a0a8", iron: "#f0dccb", crystal: "#9ff2ee" };
function drawIcon(canvas, name, tiles) {
  canvas.width = canvas.height = 32;
  const g = canvas.getContext("2d");
  const metal = METAL[Object.keys(METAL).find((m) => name.startsWith(m))] ?? "#d9c27a";
  const line = (colour, width, ...points) => {
    g.strokeStyle = colour; g.lineWidth = width; g.beginPath();
    points.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
  };
  if (/pickaxe/.test(name)) { line("#8a5a3c", 4, [7, 26], [21, 11]); line(metal, 5, [10, 6], [22, 9], [27, 21]); return; }
  if (/axe|hoe/.test(name)) { line("#8a5a3c", 4, [7, 27], [22, 8]); line(metal, 9, [13, 7], [20, 16]); return; }
  if (/shovel/.test(name)) { line("#8a5a3c", 4, [6, 27], [19, 13]); line(metal, 9, [18, 14], [25, 7]); return; }
  if (/sword|spear/.test(name)) { line(metal, 5, [11, 21], [26, 6]); line("#8a5a3c", 4, [5, 27], [11, 21]); line("#8a5a3c", 3, [7, 17], [15, 25]); return; }
  if (/armou?r|helmet|plate/.test(name)) { g.fillStyle = metal; g.beginPath(); g.moveTo(5, 6); g.lineTo(27, 6); g.lineTo(25, 20); g.lineTo(16, 28); g.lineTo(7, 20); g.fill(); return; }
  if (/seed|berry|food|bread|meat|ingot|coal$|stick/.test(name)) {
    g.fillStyle = /heart/.test(name) ? "#ff7fae" : /ingot/.test(name) ? "#f0dccb" : /coal/.test(name) ? "#3b3a4a" : "#d8b46a";
    g.beginPath(); g.ellipse(16, 17, 7, 10, 0.6, 0, 7); g.fill(); return;
  }
  const look = blockLook(name), flat = look.shape !== "cube";
  const tile = (layer) => {
    const c = document.createElement("canvas"); c.width = c.height = TILE;
    const at = layerOf(layer) * TILE * TILE * 4;
    c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(tiles.colour.slice(at, at + TILE * TILE * 4)), TILE, TILE), 0, 0);
    return c;
  };
  g.imageSmoothingEnabled = false;
  if (flat) { g.drawImage(tile(look.side ?? "unknown"), 2, 2, 28, 28); return; }
  const face = (layer, a, b, c, d, e, f, dark) => {
    g.setTransform(a, b, c, d, e, f); g.drawImage(tile(layer), 0, 0);
    g.fillStyle = `rgba(20,10,40,${dark})`; g.fillRect(0, 0, 16, 16);
  };
  face(look.top, 0.81, 0.41, -0.81, 0.41, 16, 3, 0);
  face(look.side, 0.81, 0.41, 0, 0.81, 3, 9.5, 0.16);
  face(look.side, 0.81, -0.41, 0, 0.81, 16, 16, 0.36);
}
