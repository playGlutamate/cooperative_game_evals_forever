"use strict";
// Reads a film (../README.md holds the format) and answers "what is true at frame f?".

const SNAPSHOT_EVERY = 256;
const REACH = 40; // frames to look ahead for the block that a "mine" is working on

async function unpackFilm(text) {
  const raw = Uint8Array.from(atob(text.trim()), (c) => c.charCodeAt(0));
  return readFilmBytes(raw);
}

async function readFilmBytes(raw) {
  if (raw[0] === 0x1f && raw[1] === 0x8b) {
    const stream = new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"));
    raw = new Uint8Array(await new Response(stream).arrayBuffer());
  }
  return new Film(JSON.parse(new TextDecoder().decode(raw)));
}

class Film {
  // Two keepers make two films of the same world, each about one of them. `partner` leads from one to the other.
  constructor(json, who = 0, partner = null) {
    if (json.schema !== "deeproot-film/1") throw new Error(`This is not a Deeproot film: schema ${json.schema}`);
    if (!json.frames?.length) throw new Error("This film has no frames");
    this.json = json;
    this.who = who;
    const two = json.frames[0].players?.length > 1;
    this.frames = two ? json.frames.map((f) => Film.#seenBy(f, who)) : json.frames;
    this.frames.forEach((frame) => Film.#turnBodies(frame));
    this.count = json.frames.length;
    this.size = json.size;
    this.palette = json.palette;
    this.synthetic = json.synthetic === true;
    const [X, Y, Z] = this.size;
    this.start = new Uint8Array(X * Y * Z);
    let at = 0;
    for (const [id, count] of json.blocks) { this.start.fill(id, at, at + count); at += count; }
    if (at !== this.start.length) throw new Error(`The start world has ${at} blocks, not ${this.start.length}`);
    this.#walkThrough();
    this.#findMining();
    this.partner = two ? partner ?? new Film(json, 1, this) : null;
  }

  // One frame as the film about one of two keepers has it.
  static #seenBy(f, who) { return { ...f, player: { ...f.players[who] }, inventory: f.players[who].inventory, mobs: f.mobs?.map((m) => ({ ...m })) }; }

  index(x, y, z) { return (y * this.size[2] + z) * this.size[0] + x; }

  // Everything that needs the whole film once: snapshots for seeking, inventories, events and distance walked.
  #walkThrough() {
    Object.assign(this, { snapshots: [], inventories: [], events: [], says: [], grabs: [], milestones: [], walked: [], bloomFrame: Infinity, armourFrame: Infinity, fight: [Infinity, Infinity] });
    this.latest = this.start.slice();
    this.frames.forEach((_, f) => this.#take(f));
    this.heart = this.#findSapling();
  }

  #take(f) {
    const frame = this.frames[f], before = this.frames[f - 1];
    for (const [x, y, z, id] of frame.set ?? []) this.latest[this.index(x, y, z)] = id;
    if (f % SNAPSHOT_EVERY === 0) this.snapshots.push(this.latest.slice());
    this.inventories.push(frame.inventory ?? this.inventories[f - 1] ?? {});
    const far = before ? Math.hypot(frame.player.pos[0] - before.player.pos[0], frame.player.pos[2] - before.player.pos[2]) : 0;
    this.walked.push((this.walked[f - 1] ?? 0) + (far < 4 ? far : 0));
    for (const event of frame.events ?? []) {
      event.name ??= event.mob ?? event.item ?? event.phase ?? event.by ?? "";
      const { kind, name } = event, known = { ...event, frame: f };
      this.events.push(known);
      // The tree starts to grow some frames before the milestone, which marks its last blossom.
      if (kind === "grow") this.bloomFrame = Math.min(this.bloomFrame, f);
      // The fight lasts from the worm's waking to its end, or to the end of the film.
      if (kind === "boss") this.fight[0] = Math.min(this.fight[0], f);
      if (kind === "say" && event.player === this.who) this.says.push(known);
      // Both reached for the heartroot in the same step. Each of them has an event of its own.
      if (kind === "grip_lost" && event.player === 0) this.grabs.push(f);
      // For two, the milestone is shared, so whoever makes the last piece of iron wears it from then on.
      if (frame.players && kind === "craft" && /^iron_(plate|helm|boots)$/.test(name) && event.player === this.who) this.armourFrame = f;
      if (kind !== "milestone") continue;
      this.milestones.push(known);
      if (name === "bloom") this.bloomFrame = Math.min(this.bloomFrame, f);
      if (name === "armour" && !frame.players) this.armourFrame = f;
      if (name === "boss_down") this.fight[1] = f;
    }
  }

  // A film can begin in the middle of a game, after some milestones.
  get reached() { return Math.max(this.milestones.length, this.json.result?.milestones?.length ?? 0); }

  // The film counts yaw clockwise from north (-z). Here every body is modelled looking along +z.
  static #turnBodies({ player, mobs = [] }) { for (const body of [player, ...mobs]) body.yaw = (540 - (body.yaw ?? 0)) % 360; }

  // Live games add their frames one by one. `mining` is what the game knows about the block being worked on.
  push(frame, mining) {
    if (this.partner) {
      if (this.who === 0) this.partner.push(frame, null);
      frame = Film.#seenBy(frame, this.who);
    }
    Film.#turnBodies(frame);
    this.frames.push(frame);
    const f = this.count++;
    this.mining.push(mining ? { cell: mining.cell, start: f - mining.done * 10, end: f - mining.done * 10 + 10 } : null);
    this.#take(f);
  }

  // Where the tree stands: the sapling of the start world, or else the first place the player stood.
  #findSapling() {
    const id = this.palette.indexOf("sapling"), [X, , Z] = this.size;
    const at = id < 0 ? -1 : this.start.indexOf(id);
    if (at < 0) return this.frames[0].player.pos.slice();
    return [(at % X) + 0.5, Math.floor(at / (X * Z)), (Math.floor(at / X) % Z) + 0.5];
  }

  // The film says "mine" but may not say which block, so take the nearest one that is about to change.
  #findMining() {
    this.mining = new Array(this.count).fill(null);
    let from = 0;
    while (from < this.count) {
      if (this.frames[from].player.act !== "mine") { from++; continue; }
      const { pos, target } = this.frames[from].player;
      let end = from, found = target ?? null;
      for (let f = from; f < Math.min(this.count, from + REACH); f++) {
        const player = this.frames[f].player;
        if (player.act !== "mine") break;
        if (target && String(player.target) !== String(target)) break;
        end = f;
        const near = (this.frames[f].set ?? []).filter(([x, y, z]) =>
          Math.hypot(x + 0.5 - pos[0], y - 0.5 - pos[1], z + 0.5 - pos[2]) < 6);
        if (near.length) { found ??= near[0].slice(0, 3); break; }
      }
      for (let f = from; f <= end; f++) {
        this.mining[f] = found && { cell: found, start: from, end, done: (f - from + 1) / (end - from + 1) };
      }
      from = end + 1;
    }
  }

  blocksAt(f) {
    const key = Math.floor(f / SNAPSHOT_EVERY), blocks = this.snapshots[key].slice();
    for (let i = key * SNAPSHOT_EVERY + 1; i <= f; i++) {
      for (const [x, y, z, id] of this.frames[i].set ?? []) blocks[this.index(x, y, z)] = id;
    }
    return blocks;
  }

  // Between two frames, bodies glide. A step up rises early and a step down falls late, like a small hop.
  static glide(a, b, t) {
    const jump = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) > 5;
    if (jump) return t < 0.5 ? a.slice() : b.slice();
    const rise = b[1] > a[1] ? smooth(0, 0.55, t) : smooth(0.45, 1, t);
    return [mix(a[0], b[0], t), mix(a[1], b[1], rise), mix(a[2], b[2], t)];
  }

  static turn(a, b, t) {
    const d = ((b - a + 540) % 360) - 180;
    return a + d * t;
  }

  playerAt(time) {
    const f = Math.min(this.count - 1, Math.floor(time)), g = Math.min(this.count - 1, f + 1), t = time - f;
    const a = this.frames[f].player, b = this.frames[g].player;
    const fallen = this.json.result?.status === "lost" && f === this.count - 1;
    return {
      ...(t < 0.5 ? a : b), ...(fallen ? { act: "dead" } : {}), pos: Film.glide(a.pos, b.pos, t), yaw: Film.turn(a.yaw, b.yaw, smooth(0, 0.7, t)),
      pitch: mix(a.pitch ?? 0, b.pitch ?? 0, t), walked: mix(this.walked[f], this.walked[g], t),
      moving: Math.hypot(b.pos[0] - a.pos[0], b.pos[2] - a.pos[2]) > 0.05,
      armoured: f >= this.armourFrame,
    };
  }

  mobsAt(time) {
    const f = Math.min(this.count - 1, Math.floor(time)), g = Math.min(this.count - 1, f + 1), t = time - f;
    const later = new Map((this.frames[g].mobs ?? []).map((m) => [m.id, m]));
    return (this.frames[f].mobs ?? []).map((a) => {
      const b = later.get(a.id) ?? a;
      return { ...a, pos: Film.glide(a.pos, b.pos, t), yaw: Film.turn(a.yaw ?? 0, b.yaw ?? 0, t), full: a.max_health };
    });
  }

  dayAt(time) {
    const f = Math.min(this.count - 1, Math.floor(time)), g = Math.min(this.count - 1, f + 1);
    const a = this.frames[f].day, b = this.frames[g].day;
    const d = ((b - a + 1.5) % 1) - 0.5;
    return (a + d * (time - f) + 1) % 1;
  }
}
