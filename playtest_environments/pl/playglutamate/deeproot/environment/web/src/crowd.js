"use strict";
// Every version of the bot that a round tries is one small keeper. It runs as far to the right as it did well.
// Blocks and icons are the game's own. Where a keeper stands is data; how it runs there is decoration.

const KEEPER = [
  "....ll....",
  "...ll.....",
  "..tttttt..",
  ".tttttttt.",
  ".tffffftt.",
  ".tfefeftt.",
  ".tffffftt.",
  "..tttttt..",
  ".tTTTTTTt.",
  ".tTTTTTTt.",
  "..TTTTTT..",
];
const LEGS = ["..bb..bb..", ".bb....bb."];
const RUN = 1.1; // seconds for the way
// The nine milestones as a way down and home: how deep each lies, what it is built of, and its sign.
const PLACES = [
  { deep: 0, tile: "grass_side", under: "dirt" }, { deep: 0, tile: "grass_side", under: "dirt", sign: "log" }, { deep: 0, tile: "grass_side", under: "dirt", sign: "workbench" },
  { deep: 0.3, tile: "stone", under: "stone", sign: "stone_pick" }, { deep: 0, tile: "grass_side", under: "dirt", sign: "torch" }, { deep: 0.6, tile: "iron_ore", under: "stone", sign: "ingot" },
  { deep: 0.6, tile: "stone", under: "deeprock", sign: "iron_plate" }, { deep: 1, tile: "moss_side", under: "rootrock", sign: "glowcap" }, { deep: 1, tile: "rootrock", under: "rootrock", sign: "heartroot" },
  { deep: 0, tile: "grass_side", under: "dirt", sign: "heartseed" },
];

class Crowd {
  constructor(canvas, calm) {
    this.best = new Set(); this.cheer = 0;
    this.canvas = canvas; this.calm = calm; this.members = []; this.leaving = []; this.columns = []; this.kind = null; this.tiles = paintTiles();
    this.icons = new Map(); this.squares = new Map();
    this.looks = Object.fromEntries(["plain", "kept", "faint"].map((look) => [look, LEGS.map((legs) => this.#sprite(look, legs))]));
    new ResizeObserver(() => { this.back = null; this.#place(); this.draw(); }).observe(canvas);
  }

  #sprite(look, legs) {
    const c = document.createElement("canvas"), g = c.getContext("2d");
    c.width = 10; c.height = 12;
    const colours = { ...{ plain: { l: "#83c65a", t: "#2f909a", T: "#1d5a63", f: "#f4d3b0" }, kept: { l: "#ffcf70", t: "#37a9b4", T: "#257480", f: "#f4d3b0" }, faint: { l: "#56734f", t: "#3d5a6b", T: "#2c4255", f: "#9a8c88" } }[look], e: "#33200b", b: "#3c2c3c" };
    [...KEEPER, legs].forEach((row, y) => [...row].forEach((p, x) => { if (p !== ".") { g.fillStyle = colours[p]; g.fillRect(x, y, 1, 1); } }));
    return c;
  }

  #icon(name) { if (!this.icons.has(name)) { const c = document.createElement("canvas"); drawIcon(c, name, this.tiles); this.icons.set(name, c); } return this.icons.get(name); }

  #square(name) {
    if (!this.squares.has(name)) {
      const c = document.createElement("canvas"), at = layerOf(name) * TILE * TILE * 4; c.width = c.height = TILE;
      c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(this.tiles.colour.slice(at, at + TILE * TILE * 4)), TILE, TILE), 0, 0);
      this.squares.set(name, c);
    }
    return this.squares.get(name);
  }

  // A new round: whoever is here leaves. `kind` is "fight" or "whole game", `labels` names the columns.
  begin(kind, labels) {
    this.leaving = this.calm ? [] : this.members.map((m) => ({ ...m, age: 0 }));
    this.members = []; this.best = new Set(); this.cheer = 0;
    if (kind !== this.kind || labels.length !== this.columns.length) this.leaving = [];
    this.kind = kind; this.columns = labels; this.back = null;
  }

  // Members that come at the same moment run in one after another. That order means nothing.
  add(id, column, at_once = false) {
    // Measured once more: it moves on from where it stands.
    const known = this.members.find((m) => m.id === id);
    if (known) {
      if (known.column !== column) Object.assign(known, { column, from: Math.max(-20, known.x), age: this.calm || at_once ? RUN : Math.min(known.age, 0) });
      this.#place();
      return;
    }
    const latest = Math.min(0, ...this.members.slice(-1).map((m) => m.age - 0.12));
    this.members.push({ id, column, age: this.calm || at_once ? RUN : latest });
    this.#place();
  }

  // The best of the round get a golden leaf, once all are there.
  keep(best, at_once = false) { this.best = new Set(best); this.cheer = this.calm || at_once ? 0 : 1.2; }

  get arrived() { return this.members.every((m) => m.age >= RUN); }
  get busy() { return !this.arrived || this.leaving.length > 0 || this.cheer > 0; }

  // --- places ---

  #measure() {
    this.wide = this.canvas.clientWidth; this.high = this.canvas.clientHeight;
    this.side = this.kind === "fight" ? Math.min(190, this.wide * 0.18) : 0; // room for the worm
    this.each = (this.wide - this.side) / Math.max(1, this.columns.length);
    this.floor = this.high - 48; this.top = this.kind === "fight" ? this.floor : this.high * 0.4;
  }

  #ground(column) { return this.kind === "fight" ? this.floor : mix(this.top, this.floor, PLACES[column].deep); }

  #place() {
    if (!this.columns.length) return;
    this.#measure();
    const small = this.wide < 700, step = small ? 9 : 18, row = Math.max(1, Math.floor((this.each - 10) / step));
    this.size = small ? 1.5 : 3; this.rise = small ? 7 : 11;
    const counts = this.columns.map(() => 0), all = this.columns.map((_, c) => this.members.filter((m) => m.column === c).length);
    for (const m of this.members) {
      const n = counts[m.column]++, line = Math.floor(n / row), full = Math.min(row, all[m.column] - line * row);
      m.x = (m.column + 0.5) * this.each + ((n % row) - (full - 1) / 2) * step + (line % 2 ? step * 0.3 : 0);
      // However many there are, they fit below the top.
      const lines = Math.ceil(all[m.column] / row), ground = this.#ground(m.column);
      m.line = line; m.y = ground - line * Math.min(this.rise, (ground - 12 * this.size - 14) / Math.max(1, lines));
    }
  }

  // --- drawing ---

  advance(dt) {
    for (const m of this.members) m.age = Math.min(RUN, m.age + dt);
    for (const m of this.leaving) m.age += dt;
    this.leaving = this.leaving.filter((m) => m.age < 0.5);
    if (this.arrived) this.cheer = Math.max(0, this.cheer - dt);
  }

  draw() {
    if (!this.columns.length || !this.canvas.clientWidth) return;
    const ratio = Math.min(2, devicePixelRatio || 1), g = this.canvas.getContext("2d");
    if (!this.back) { this.#place(); this.back = this.#backdrop(ratio); this.canvas.width = this.back.width; this.canvas.height = this.back.height; }
    g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(this.back, 0, 0); g.setTransform(ratio, 0, 0, ratio, 0, 0); g.imageSmoothingEnabled = false;
    for (const m of this.leaving) { g.globalAlpha = 1 - m.age / 0.5; this.#keeper(g, "faint", m.x, m.y + m.age * 30, 0); }
    g.globalAlpha = 1;
    const all = this.arrived && this.best.size > 0;
    for (const m of [...this.members].filter((m) => m.age > 0).sort((a, b) => b.line - a.line || a.x - b.x)) {
      const kept = all && this.best.has(m.id), t = m.age / RUN, x = mix(m.from ?? -20, m.x, 1 - (1 - t) ** 2);
      const under = clamp(Math.floor(x / this.each), 0, this.columns.length - 1), ground = t < 1 ? mix(this.#ground(under), m.y, t ** 3) : m.y;
      const hop = kept && this.cheer ? Math.abs(Math.sin(this.cheer * 8 + m.x)) * 9 : t < 1 ? Math.abs(Math.sin(t * 16)) * 4 : 0;
      this.#keeper(g, kept ? "kept" : all ? "faint" : "plain", x, ground - hop, t < 1 ? Math.floor(t * 12) % 2 : 0);
    }
  }

  #keeper(g, look, x, y, step) { const s = this.size; g.drawImage(this.looks[look][step], Math.round(x - 5 * s), Math.round(y - 12 * s), 10 * s, 12 * s); }

  #backdrop(ratio) {
    const c = document.createElement("canvas"), g = c.getContext("2d"), { wide, high, each, floor, top } = this, fight = this.kind === "fight";
    c.width = Math.round(wide * ratio); c.height = Math.round(high * ratio); g.scale(ratio, ratio); g.imageSmoothingEnabled = false;
    const sky = g.createLinearGradient(0, 0, 0, high);
    for (const [at, colour] of fight ? [[0, "#1b1430"], [0.8, "#3b2450"]] : [[0, "#5f8fc4"], [top / high, "#f0c9a8"]]) sky.addColorStop(at, colour);
    g.fillStyle = sky; g.fillRect(0, 0, wide, high);
    const lay = (name, x, y, w, h, dark = 0) => {
      g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip();
      for (let v = y; v < y + h; v += 32) for (let u = Math.floor(x / 32) * 32; u < x + w; u += 32) g.drawImage(this.#square(name), u, v, 32, 32);
      if (dark) { g.fillStyle = `rgba(18,12,36,${dark})`; g.fillRect(x, y, w, h); }
      g.restore();
    };
    if (fight) {
      lay("rootrock", 0, 0, wide, 26, 0.45);
      for (let i = 0; i < wide / 46; i++) lay("root", i * 46 + hash2(i, 3) * 30, 26, 8, 10 + hash2(i, 5) * 44, 0.4);
      lay("moss_side", 0, floor, wide, 24); lay("rootrock", 0, floor + 24, wide, 24, 0.55);
      this.#worm(g, wide - this.side * 0.52, floor);
    } else {
      // The tree that blooms at the end of the way.
      const at = (PLACES.length - 0.5) * each, s = Math.min(22, top / 5);
      for (let v = 1; v <= 3; v++) g.drawImage(this.#square("log_side"), at - s / 2, top - v * s, s, s);
      for (const [v, from, to] of [[2, -2, 2], [3, -3, 3], [4, -2, 2]]) for (let u = from; u <= to; u++) if (hash2(u, v, 8) > 0.12 && (v > 2 || u)) g.drawImage(this.#square("blossom"), at + (u - 0.5) * s, top - (v + 0.6) * s, s, s);
      PLACES.forEach(({ tile, under, sign }, i) => {
      const x = i * each, y = this.#ground(i);
      if (y > top) { g.fillStyle = "#171127e8"; g.fillRect(x, top, each + 1, y - top); if (PLACES[i].deep > 0.5) lay("grass_side", x, top, each + 1, 14); }
      lay(tile, x, y, each + 1, 32); lay(under, x, y + 32, each + 1, high, 0.15);
      g.fillStyle = "#120c24b0"; g.fillRect(x, floor + 24, each + 1, 24);
      if (sign && each > 60) { g.globalAlpha = 0.95; g.drawImage(this.#icon(sign), x + each - 30, y - 28, 26, 26); g.globalAlpha = 1; }
      });
    }
    g.fillStyle = "#fff7ec"; g.textAlign = "center"; g.textBaseline = "middle";
    const narrow = each < 70;
    g.font = `600 ${narrow ? 12 : 13}px ui-rounded, system-ui, sans-serif`;
    this.columns.forEach((label, i) => g.fillText(narrow ? String(i) : label, (i + 0.5) * each, floor + 36, each - 4));
    return c;
  }

  // The Gnaw, seen from the side: plates that arch out of the ground, and a mouth that looks at the keepers.
  #worm(g, x, floor) {
    const u = this.side / 24, block = (a, b, w, h, colour) => { g.fillStyle = colour; g.fillRect(Math.round(x + a * u), Math.round(floor + b * u), Math.ceil(w * u), Math.ceil(h * u)); };
    [[8, -4], [6, -7], [3, -9.5], [-0.5, -11]].forEach(([a, b], i) => { block(a - 2.5, b, 5.4, 5.4, i % 2 ? "#5a3a58" : "#6d4568"); block(a - 2.5, b, 5.4, 1, "#8d5c80"); block(a - 1, b + 1.8, 2, 1.6, "#ff7fae"); });
    block(-8, -13, 7.5, 7.5, "#7b4d73"); block(-8, -13, 7.5, 1.2, "#a06a90"); block(-9.5, -11, 3.5, 4.4, "#2b1026"); block(-7.8, -10, 1.8, 2.4, "#ff7fae");
    for (const b of [-11.4, -7.4]) for (const a of [-9.4, -7.9]) block(a, b, 0.8, 1.2, "#f5e6c7");
    block(-4.4, -11, 1.3, 1.3, "#ffcf70");
  }
}
