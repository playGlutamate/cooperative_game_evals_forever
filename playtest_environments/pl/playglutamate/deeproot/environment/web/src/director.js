"use strict";
// Decides how long each moment lasts and where the camera stands. The whole film is known in advance, so
// cuts land before the milestones, and dull stretches race by.

const PACE = 7; // frames a second when every step is shown
const CUT_SECONDS = 88; // about how long the short version runs
const INTRO = 5; // seconds of flying in before the first step
const WAIT = 3; // the most seconds for a keeper that stands still while nothing happens
const REEL = 40, REEL_INTRO = 2.6, REEL_HOLD = 5; // the same for a film of moments: all of it, the start, and the end
const HOLD = 7; // seconds on the last picture, for the bloom

class Timeline {
  // `cut` true: the short version. False: every step at a steady pace.
  // `moments`: only these stretches of frames, one after the other. Between them the film is cut.
  constructor(film, cut, moments = null) {
    this.film = film;
    const n = film.count, cost = new Float32Array(n).fill(1 / PACE);
    if (moments) {
      const all = moments.reduce((sum, [from, to]) => sum + to + 1 - from, 0), each = clamp((REEL - REEL_INTRO - REEL_HOLD) / all, 1 / 16, 1 / 6);
      cost.fill(0); for (const [from, to] of moments) cost.fill(each, from, to + 1);
    } else if (cut) {
      const interest = new Float32Array(n).fill(0.02);
      const lift = (from, to, value) => { for (let f = Math.max(0, Math.floor(from)); f < Math.min(n, to); f++) interest[f] = Math.max(interest[f], value); };
      lift(0, 20, 0.7); lift(n - 30, n, 0.8);
      for (const e of film.events) {
        if (e.kind === "milestone") lift(e.frame - 12, e.frame + 13, 1);
        else if (e.kind === "boss" && e.name === "wake") lift(e.frame - 3, e.frame + 20, 0.9);
        else if (e.kind === "boss" && e.name === "wounded") lift(e.frame - 2, e.frame + 2, 0.55);
        else if (e.kind === "gall") lift(e.frame - 8, e.frame + 6, 0.8);
        // Two keepers fight for long. There, the moments of the open shell matter, and not every scratch.
        else if ((e.kind === "hurt" || e.kind === "kill") && !(film.partner && e.frame > film.fight[0] + 20 && e.frame < film.fight[1])) lift(e.frame - 7, e.frame + 5, 0.8);
      }
      for (const f of film.grabs ?? []) lift(f - 4, f + 6, 0.9);
      film.frames?.forEach((frame, f) => { if (frame.shell === "open") lift(f - 5, f + 4, 0.9); });
      if (film.bloomFrame < Infinity) lift(film.bloomFrame, n, 0.8);
      let full = 0, dull = 0;
      for (const v of interest) if (v > 0.5) full += v / PACE; else dull++;
      // Dull frames share what is left of the time, at no more than 60 and no less than 9 frames a second.
      const each = clamp((CUT_SECONDS - full) / Math.max(1, dull), 1 / 60, 1 / 9);
      for (let f = 0; f < n; f++) cost[f] = interest[f] > 0.5 ? interest[f] / PACE : each;
      // Ease between fast and slow.
      const soft = new Float32Array(n);
      for (let f = 0; f < n; f++) { let sum = 0, w = 0; for (let k = -5; k <= 5; k++) if (cost[f + k]) { sum += cost[f + k]; w++; } soft[f] = sum / w; }
      cost.set(soft);
      if (film.frames) this.#hurryWaiting(cost);
      // The way home, from the dead worm to the sapling, is worth a shot of its own.
      const from = film.fight[1] + 12, to = Math.min(n, film.bloomFrame - 12);
      if (to - from > 5) {
        const spent = cost.subarray(from, to).reduce((a, b) => a + b, 0);
        for (let f = from; f < to && spent < 4.5; f++) cost[f] *= 4.5 / spent;
      }
    }
    // A page that explains a fight wants it slower, and time to read at certain steps.
    if (film.told) {
      const { from, to, slower, steps, read } = film.told;
      for (let f = Math.max(0, from); f < Math.min(n, to); f++) cost[f] = Math.max(cost[f], 1 / PACE) * slower;
      for (const f of steps) if (f < n) cost[f] += read;
    }
    this.at = new Float64Array(n + 1);
    this.at[0] = moments ? REEL_INTRO : INTRO;
    for (let f = 0; f < n; f++) this.at[f + 1] = this.at[f] + cost[f];
    this.length = this.at[n] + (moments ? REEL_HOLD : HOLD);
    this.scenes = moments?.map(([from, to]) => [this.at[from], this.at[to + 1]]);
    this.shared = film.partner ? this.#meetings() : [];
  }

  // Bots can stand still for hundreds of steps, also until they starve. That is told in a moment.
  #hurryWaiting(cost) {
    const { frames, count, partner } = this.film, foe = /^(husk|rootling|ember|gnaw)/;
    if (partner) return;
    const waits = (f) => {
      const { player, events = [] } = frames[f], before = frames[Math.max(0, f - 1)].player;
      return ["idle", "hurt", "eat"].includes(player.act) && String(player.pos) === String(before.pos) && events.every((e) => ["dusk", "dawn"].includes(e.kind) || (e.kind === "hurt" && !foe.test(e.by)) || (e.kind === "kill" && e.by === "sun"));
    };
    for (let f = 0; f < count; f++) {
      if (!waits(f)) continue;
      let end = f, spent = 0;
      while (end < count && waits(end)) spent += cost[end++];
      if (spent > WAIT) for (let k = f; k < end; k++) cost[k] *= WAIT / spent;
      f = end;
    }
  }

  // When two keepers are close enough for one picture: [from, to] in seconds. Never shorter than a proper shot.
  #meetings() {
    const { film } = this, spans = [], bloom = film.bloomFrame < Infinity ? this.second(film.bloomFrame) - 1.6 : this.at[film.count] - 0.3;
    let close = true, from = 0;
    for (let s = 0; s <= this.length; s += 0.1) {
      const f = this.frame(s), far = len3(sub3(film.playerAt(f).pos, film.partner.playerAt(f).pos));
      const now = s < INTRO + 0.5 || s >= bloom || far < (close ? 12 : 8);
      if (now && !close) from = s;
      if (!now && close) spans.push([from, s]);
      close = now;
    }
    if (close) spans.push([from, Infinity]);
    const joined = [];
    for (const span of spans) if (joined.length && span[0] - joined.at(-1)[1] < 2.5) joined.at(-1)[1] = span[1]; else joined.push(span);
    return joined.filter(([a, b]) => b - a > 2.5);
  }

  together(second) { return this.shared.some(([a, b]) => second >= a && second < b); }

  frame(second) {
    const { at } = this, n = this.film.count;
    if (second <= at[0]) return 0;
    let lo = 0, hi = n;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (at[mid] <= second) lo = mid; else hi = mid; }
    return Math.min(n - 1, lo + clamp((second - at[lo]) / (at[lo + 1] - at[lo] || 1)));
  }

  second(frame) { return this.at[clamp(Math.floor(frame), 0, this.film.count)]; }
  rate(second) { return this.scenes ? PACE : (this.frame(second + 0.25) - this.frame(second - 0.25)) * 2; }
}

class Director {
  constructor(film, world, timeline, calm) {
    this.film = film; this.world = world; this.timeline = timeline; this.calm = calm;
    this.#smoothPath();
    this.#plan();
  }

  // The camera follows a softened path, so single steps and hops do not shake it.
  #smoothPath() {
    const { film } = this, n = film.count, raw = film.frames.map((f) => f.player.pos);
    const blur = (sigma) => {
      const reach = Math.ceil(sigma * 2.5), w = Array.from({ length: reach * 2 + 1 }, (_, i) => Math.exp(-(((i - reach) / sigma) ** 2) / 2));
      return raw.map((_, f) => {
        const p = [0, 0, 0]; let sum = 0;
        for (let k = -reach; k <= reach; k++) { const q = raw[clamp(f + k, 0, n - 1)]; for (let c = 0; c < 3; c++) p[c] += q[c] * w[k + reach]; sum += w[k + reach]; }
        return p.map((v) => v / sum);
      });
    };
    this.path = blur(3.5); this.slow = blur(14);
    if (film.partner) {
      raw.forEach((p, f) => { raw[f] = mix3(p, film.partner.frames?.[f].player.pos ?? p, 0.5); });
      this.middle = blur(3.5); this.slowMiddle = blur(14);
    }
    this.head = new Float32Array(n);
    let heading = (film.frames[0].player.yaw * Math.PI) / 180;
    for (let f = 0; f < n; f++) {
      const a = this.slow[Math.max(0, f - 4)], b = this.slow[Math.min(n - 1, f + 10)], far = Math.hypot(b[0] - a[0], b[2] - a[2]);
      const want = far > 0.8 ? Math.atan2(b[0] - a[0], b[2] - a[2]) : (film.frames[f].player.yaw * Math.PI) / 180;
      let d = want - heading; d -= Math.round(d / (Math.PI * 2)) * Math.PI * 2;
      heading += d * 0.07;
      this.head[f] = heading;
    }
  }

  #lerp(path, f) { const i = Math.floor(f), j = Math.min(i + 1, path.length - 1); return mix3(path[i], path[j], f - i); }

  #plan() {
    const { film, timeline } = this, anchors = [];
    if (film.bloomFrame < Infinity) anchors.push({ from: timeline.second(film.bloomFrame) - 1.6, to: timeline.length, kind: "bloom" });
    for (const m of film.milestones) {
      const s = timeline.second(m.frame);
      if (m.name !== "bloom") anchors.push({ from: Math.max(INTRO + 0.5, s - 2.2), to: s + (m.name === "boss_down" ? 0.9 : 3), kind: m.name === "boss_down" ? "duel" : "hero" });
    }
    for (const e of film.events) if (e.kind === "boss" && e.name === "wake") anchors.push({ from: timeline.second(e.frame) - 0.5, to: timeline.second(e.frame) + 4.5, kind: "duel" });
    // A run that stops before the bloom ends on the whole island.
    if (film.bloomFrame === Infinity) anchors.push({ from: timeline.at[film.count] - 0.3, to: timeline.length, kind: "wide" });
    anchors.push({ from: 0, to: INTRO + 0.5, kind: "opening" });
    anchors.sort((a, b) => a.from - b.from);
    const shots = timeline.scenes ? this.#scenes() : [];
    let at = 0;
    const fill = (from, to) => {
      const parts = Math.max(1, Math.round((to - from) / (timeline.frame((from + to) / 2) > film.fight[0] && timeline.frame((from + to) / 2) < film.fight[1] ? 3.5 : 6)));
      for (let i = 0; i < parts; i++) shots.push({ from: mix(from, to, i / parts), to: mix(from, to, (i + 1) / parts), kind: null });
    };
    for (const a of timeline.scenes ? [] : anchors) {
      const from = Math.max(at, a.from);
      if (a.to - from < 1.5) { if (shots.length) at = shots.at(-1).to = Math.max(at, a.to); continue; }
      if (from - at > 2.4) fill(at, from); else if (shots.length) shots.at(-1).to = from;
      shots.push({ ...a, from: shots.length ? from : 0 });
      at = a.to;
    }
    if (!timeline.scenes && timeline.length - at > 0.2) fill(at, timeline.length);
    // A change between one picture and two is always a cut.
    for (const edge of timeline.shared.flat()) {
      const i = shots.findIndex((s) => edge > s.from && edge < s.to), shot = shots[i];
      if (!shot) continue;
      if (i && edge - shot.from < 1) shots[i - 1].to = shot.from = edge;
      else if (shots[i + 1] && shot.to - edge < 1) shots[i + 1].from = shot.to = edge;
      else { shots.splice(i + 1, 0, { ...shot, from: edge }); shot.to = edge; }
    }
    let turn = film.who * 2, last = film.who * 2;
    for (const shot of shots) {
      shot.pair = timeline.together((shot.from + shot.to) / 2);
      const mid = timeline.frame((shot.from + shot.to) / 2), fast = timeline.rate((shot.from + shot.to) / 2) > 20;
      const under = [0, 0.25, 0.5, 0.75, 1].some((u) => this.#buried(timeline.frame(mix(shot.from, shot.to, u))));
      if (mid >= film.fight[0] && mid <= film.fight[1] + 4) shot.kind = "duel";
      shot.kind ??= under ? "cave" : fast ? ["wide", "crane", "side"][turn++ % 3] : ["follow", "orbit", "side", "crane"][turn++ % 4];
      if (under && shot.kind === "hero") shot.kind = "cave";
      this.#place(shot, last);
      last = shot.turn;
    }
    this.shots = shots.flatMap((shot) => this.#halve(shot));
  }

  // A film of moments: each has a shot of its own, or two if it is long. Cuts are where the film is cut.
  #scenes() {
    const { film, timeline } = this, { scenes, length } = timeline, end = film.bloomFrame < Infinity ? timeline.second(film.bloomFrame) : timeline.at.at(-1), shots = [{ from: 0, to: scenes[0][0] + 0.2, kind: "opening" }];
    for (const [from, to] of scenes) {
      const a = Math.max(from, shots.at(-1).to), b = Math.min(to, end), parts = Math.max(1, Math.round((b - a) / 4));
      if (b - a > 0.3) for (let i = 0; i < parts; i++) shots.push({ from: mix(a, b, i / parts), to: mix(a, b, (i + 1) / parts), kind: null });
    }
    shots.push({ from: shots.at(-1).to, to: length, kind: film.bloomFrame < Infinity ? "bloom" : null });
    return shots;
  }

  #buried(f) {
    const p = this.film.frames[Math.floor(f)].player.pos;
    for (let y = p[1] + 2; y < this.film.size[1]; y++) {
      const id = this.film.frames.length ? this.film.start[this.film.index(clamp(Math.floor(p[0]), 0, this.film.size[0] - 1), Math.floor(y), clamp(Math.floor(p[2]), 0, this.film.size[2] - 1))] : 0;
      if (this.world.opaque[id] && !/log|root$|heart/.test(this.world.names[id])) return true;
    }
    return false;
  }

  // Try every side and keep the one that sees the player best, away from the last shot's side.
  #place(shot, last) {
    shot.turn = last;
    if (["wide", "follow"].includes(shot.kind)) { shot.turn = last + 1.3; return; }
    const blocks = this.film.blocksAt(Math.floor(this.timeline.frame((shot.from + shot.to) / 2)));
    const solid = (p) => {
      const [x, y, z] = p.map(Math.floor), [X, Y, Z] = this.film.size;
      return x >= 0 && y >= 0 && z >= 0 && x < X && y < Y && z < Z && this.world.shape[blocks[this.film.index(x, y, z)]] === "cube";
    };
    const samples = shot.kind === "opening" ? [0.55, 0.7, 0.85, 1] : shot.kind === "duel" ? [0.05, 0.2, 0.35, 0.5, 0.65, 0.8, 0.95] : [0.05, 0.35, 0.65, 0.95], home = shot.kind === "opening" ? 2.5 : 0;
    const kept = {};
    let best = -Infinity;
    const places = shot.kind === "duel" ? [[0, 1], [2, 1], [0, 0.65], [2, 0.65], [4, 0.8]] : [[0, 1]];
    for (let n = 0; n < places.length * 16; n++) {
      const i = n % 16, [rise, near] = places[(n - i) / 16];
      Object.assign(shot, { rise, near });
      const turn = home + (i * Math.PI) / 8;
      let score = -Math.max(0, 0.8 - Math.abs(Math.atan2(Math.sin(turn - last), Math.cos(turn - last)))) * 0.5 + hash2(i, Math.floor(shot.from * 10)) * 0.12;
      let sight = 0, view = 0;
      for (const u of samples) {
        const { eye, target } = this.#aim({ ...shot, turn }, u), bodies = this.#bodies(shot, u), d = sub3(eye, target), steps = Math.ceil(len3(d) / 0.35), across = unit3(cross3(d, [0, 1, 0]));
        let clear = steps;
        for (let s = 2; s <= steps; s++) {
          const q = add3(target, d, s / steps);
          if (solid(q) || (s > 3 && (solid(add3(q, across, 0.6)) || solid(add3(q, across, -0.6)))) || (s > steps * 0.45 && bodies.some((b) => len3(sub3(b, q)) < 1.8))) { clear = s; break; }
        }
        sight += clear / steps / samples.length;
        if (shot.kind === "duel") view += this.#both({ ...shot, turn }, u, solid) / samples.length;
      }
      score += sight * 5 + view * 14 - rise * 0.15;
      // Milestones are worth a look at the keeper's face.
      const yaw = (this.film.playerAt(this.timeline.frame((shot.from + shot.to) / 2)).yaw * Math.PI) / 180;
      if (shot.kind === "hero" || shot.kind === "cave") score += Math.cos(turn - yaw - 0.5) * 0.9;
      const foe = shot.kind === "duel" && this.#boss(shot);
      if (foe) score += Math.cos(turn - (foe.yaw * Math.PI) / 180 - 0.5) * 1.5;
      if (shot.pair) {
        // From the side, so that neither keeper stands in front of the other. The opening ends on them.
        const f = this.timeline.frame(mix(shot.from, shot.to, shot.kind === "opening" ? 1 : 0.5)), line = sub3(this.film.partner.playerAt(f).pos, this.film.playerAt(f).pos);
        score += Math.abs(Math.sin(turn - Math.atan2(line[0], line[2]))) * 3;
      }
      if (score > best) { best = score; Object.assign(kept, { turn, sight, view, rise, near }); }
    }
    Object.assign(shot, kept);
    if (shot.kind === "bloom") this.#climb(shot, this.film.blocksAt(this.film.count - 1));
    // No room for a camera: open the island and look in from the side.
    if ((shot.kind === "cave" && shot.sight < 0.93) || (shot.kind === "hero" && shot.sight < 0.7)) this.#slice(shot);
  }

  // The bloom must be seen: where trees stand in the way, the camera climbs until the view is clear.
  #climb(shot, blocks) {
    const [X, Y, Z] = this.film.size, heart = this.film.heart;
    const cube = ([x, y, z]) => x >= 0 && y >= 0 && z >= 0 && x < X && y < Y && z < Z && this.world.shape[blocks[this.film.index(x | 0, y | 0, z | 0)]] === "cube";
    const need = Array.from({ length: 21 }, (_, i) => {
      const { eye, target } = this.#aim(shot, i / 20);
      for (let h = 0; h < 32; h++) {
        const from = add3(eye, [0, h, 0]), d = sub3(target, from), side = unit3(cross3(d, [0, 1, 0])), steps = Math.ceil(len3(d) / 0.4);
        let clear = true;
        for (let s = 0; s <= steps && clear; s++) {
          const q = add3(from, d, s / steps);
          // The tree itself, around the heart, may of course be in the picture.
          if (Math.hypot(q[0] - heart[0], q[2] - heart[2]) < 8.5) break;
          clear = ![-1.6, 0, 1.6].some((w) => cube(add3(q, side, w)));
        }
        if (clear) return h;
      }
      return 32;
    });
    shot.lift = need.map((_, i) => Math.max(...need.slice(Math.max(0, i - 2), i + 3)));
  }

  #bodies(shot, u) {
    return this.film.mobsAt(this.timeline.frame(mix(shot.from, shot.to, u))).map((m) => add3(m.pos, [0, 0.7, 0]));
  }

  // The worm circles, so one side rarely stays good. A fight shot that loses the keeper is cut in two.
  #halve(shot) {
    if (shot.kind !== "duel" || shot.view > 0.93 || shot.to - shot.from < 2) return [shot];
    const middle = (shot.from + shot.to) / 2, a = { ...shot, to: middle }, b = { ...shot, from: middle };
    this.#place(a, shot.turn); this.#place(b, a.turn);
    return (a.view + b.view) / 2 > shot.view + 0.03 ? [a, b].flatMap((s) => this.#halve(s)) : [shot];
  }

  // 1 if the camera sees the keeper past rock and past the worm's body, and the worm's head too; less if not.
  #both(shot, u, solid) {
    const f = this.timeline.frame(mix(shot.from, shot.to, u)), { eye } = this.#aim(shot, u), mobs = this.film.mobsAt(f);
    const chest = add3(this.film.playerAt(f).pos, [0, 1.2, 0]), worm = mobs.filter((m) => m.kind.startsWith("gnaw")).map((m) => add3(m.pos, [0, 0.6, 0]));
    const open = (goal, bodies) => {
      const d = sub3(goal, eye), far = len3(d);
      for (let s = 0.2; s < far - 0.35; s += 0.2) { const q = add3(eye, d, s / far); if (solid(q) || bodies.some((b) => Math.max(...sub3(b, q).map(Math.abs)) < 0.68)) return 0; }
      return 1;
    };
    return open(chest, worm) * 0.4 + open(add3(chest, [0, -0.6, 0]), worm) * 0.4 + (worm.length ? open(worm[0], []) * 0.2 : 0.2);
  }

  #boss(shot) {
    const f = Math.floor(this.timeline.frame((shot.from + shot.to) / 2));
    return (this.film.frames[f].mobs ?? []).find((m) => m.kind === "gnaw");
  }

  // Cut across the direction in which the player moves least. The cut itself follows the player.
  #slice(shot) {
    const a = Math.floor(this.timeline.frame(shot.from)), b = Math.ceil(this.timeline.frame(shot.to));
    const steps = this.film.frames.slice(a, b + 1).map((f) => f.player.pos), low = [0, 2].map((k) => Math.min(...steps.map((p) => p[k]))), high = [0, 2].map((k) => Math.max(...steps.map((p) => p[k])));
    const pick = high[0] - low[0] < high[1] - low[1] ? 0 : 1, size = this.film.size[pick * 2];
    // Look from the side with less rock in the way of the light: the nearer edge.
    const side = high[pick] > size / 2 ? 1 : -1;
    shot.kind = "section"; shot.slice = { axis: pick * 2, side };
    shot.turn = pick === 0 ? (side * Math.PI) / 2 : side > 0 ? 0 : Math.PI;
  }

  #aim(shot, u) {
    const f = this.timeline.frame(mix(shot.from, shot.to, u)), p = this.#lerp(shot.pair ? this.middle : this.path, f), slow = this.#lerp(shot.pair ? this.slowMiddle : this.slow, f);
    const head = this.head[Math.floor(f)], [X, , Z] = this.film.size, ground = this.film.heart[1], e = u * u * (3 - 2 * u), long = shot.to - shot.from;
    const around = (c, turn, r, h) => [c[0] + Math.sin(turn) * r, c[1] + h, c[2] + Math.cos(turn) * r];
    // Two keepers in one picture need more room than one.
    const room = shot.pair ? 1 + clamp(len3(sub3(this.film.playerAt(f).pos, this.film.partner.playerAt(f).pos)) - 2, 0, 12) / 9 : 1;
    const by = (c, turn, r, h) => around(c, turn, r * room, h * room);
    const chest = add3(p, [0, 1.1, 0]);
    switch (shot.kind) {
      case "opening": {
        // From the whole island down to the keeper beside the sapling.
        const t = smooth(0.08, 0.95, u), c = mix3([X / 2, ground - 7, Z / 2], chest, smooth(0, 0.75, t));
        return { eye: around(c, shot.turn + (1 - t) * 1.1, mix(86, 6.5, Math.pow(t, 0.8)), mix(34, 2.6, t * t)), target: c, fov: mix(0.72, 0.85, t), free: t < 0.8 };
      }
      case "wide": return { eye: around([X / 2, ground, Z / 2], shot.turn + u * 0.35, 76, 28 - e * 6), target: [X / 2, ground - 7, Z / 2], fov: 0.72, free: true };
      case "section": {
        // Where many steps go by in a second, the calmer of the two paths.
        const c = add3(mix3(this.#lerp(this.path, f), this.#lerp(this.slow, f), smooth(12, 40, this.timeline.rate(mix(shot.from, shot.to, u)))), [0, 0.2, 0]);
        return { eye: around(c, shot.turn + mix(-0.32, 0.32, u), mix(9.6, 7.4, e), 2), target: c, fov: 0.85, free: true };
      }
      case "bloom": {
        const heart = this.film.heart, t = smooth(0.0, 0.8, u), i = Math.min(19, Math.floor(u * 20)), lift = shot.lift ?? [];
        const climb = mix(lift[i] ?? 0, lift[i + 1] ?? 0, smooth(0, 1, u * 20 - i));
        const c = add3(heart, [0, mix(mix(1.2, 9, smooth(0.05, 0.4, u)), 5.5, smooth(0.5, 0.9, u)), 0]);
        return { eye: around(c, shot.turn + u * 1.5, mix(9, 37, t), mix(4.5, 13, smooth(0, 0.3, u)) + climb), target: c, fov: mix(0.85, 0.8, t), free: true };
      }
      case "hero": return { eye: by(p, shot.turn + (u - 0.5) * 0.7, mix(6.6, 5, e), mix(2.2, 1.5, e)), target: add3(p, [0, 0.45, 0]), fov: 0.8 };
      case "duel": {
        const boss = this.film.mobsAt(f).find((m) => m.kind === "gnaw");
        // Between the two, but never far from the keeper: the worm may still be on its way.
        const gap = boss ? sub3(add3(boss.pos, [0, 1.4, 0]), chest) : [0, 0, 0], c = add3(chest, gap, 0.5 * Math.min(1, 7 / Math.max(1, len3(gap))));
        c[1] = Math.max(c[1], chest[1]);
        return { eye: by(c, shot.turn + (u - 0.5) * 0.9, mix(9.5, 8, e) * (shot.near ?? 1), mix(4.6, 3.4, e) + (shot.rise ?? 0)), target: c, fov: 0.95 };
      }
      case "cave": return { eye: by(p, shot.turn + (u - 0.5) * 0.4, 4.6, 2.2), target: chest, fov: 1.0 };
      case "shoulder": return { eye: by(p, head + Math.PI + 0.35, 3.8, 2.5), target: add3(p, [Math.sin(head) * 1.5, 1.1, Math.cos(head) * 1.5]), fov: 1.05 };
      case "side": return { eye: by(slow, shot.turn + (u - 0.5) * 0.25, 9, 2.4), target: add3(slow, [0, 1.3, 0]), fov: 0.75 };
      case "crane": return { eye: by(p, shot.turn + u * 0.35, mix(7, 17, e), mix(2.5, 13, e)), target: chest, fov: 0.8 };
      case "orbit": return { eye: by(slow, shot.turn + (u - 0.5) * Math.min(1.1, long * 0.14), 9, 4.6), target: add3(slow, [0, 1.1, 0]), fov: 0.8 };
      default: return { eye: by(slow, head + Math.PI + 0.25, 6.8, 3.6), target: add3(p, [Math.sin(head) * 1.2, 1.2, Math.cos(head) * 1.2]), fov: 0.88 };
    }
  }

  shotAt(second) { return this.shots.find((s) => second < s.to) ?? this.shots.at(-1); }

  camera(second) {
    const shot = this.shotAt(second), u = clamp((second - shot.from) / (shot.to - shot.from));
    // Reduced motion: every shot is a still picture from its middle, and only cuts remain.
    const view = this.#aim(shot, this.calm ? (shot.kind === "bloom" || shot.kind === "opening" ? 1 : 0.5) : u);
    const at = shot.slice && Math.floor(this.film.playerAt(this.timeline.frame(second)).pos[shot.slice.axis]);
    return { ...view, shot, slice: shot.slice ? { ...shot.slice, at } : null };
  }
}

// Keeps a camera out of the rock: pull it toward what it looks at, quickly in and slowly out.
class Rig {
  constructor(world) { this.world = world; this.pull = 1; this.shot = null; }
  settle(view, dt) {
    if (view.free) { this.pull = 1; this.shot = view.shot; return view; }
    // Look over a ledge rather than into it.
    let lift = 0;
    while (lift < 4 && this.world.blocksView(add3(view.target, [0, lift, 0]))) lift++;
    if (lift) view = { ...view, target: add3(view.target, [0, lift, 0]), eye: add3(view.eye, [0, lift, 0]) };
    const d = sub3(view.eye, view.target), far = len3(d), sideways = unit3(cross3(d, [0, 1, 0]));
    let reach = this.world.reach(view.target, view.eye, view.throughLeaves);
    for (const s of [-0.3, 0.3]) reach = Math.min(reach, this.world.reach(view.target, add3(view.eye, sideways, s), view.throughLeaves) + 0.25);
    const want = clamp((reach - 0.35) / far, 0.22, 1);
    this.pull = view.shot !== this.shot ? want : want < this.pull ? mix(this.pull, want, 1 - Math.exp(-dt * 14)) : mix(this.pull, want, 1 - Math.exp(-dt * 1.6));
    this.shot = view.shot;
    return { ...view, eye: add3(view.target, d, this.pull) };
  }
}

// Tall screens get a wider lens, so that the keeper does not fill the phone.
const lensFor = (fov, aspect) => (aspect < 1 ? 2 * Math.atan(Math.tan(fov / 2) * mix(1, 1.45, clamp((1 - aspect) * 1.8))) : fov);

// Turns the camera toward `subject`, just as far as it takes to have it well inside this shape of screen.
function keepInFrame(view, subject, aspect) {
  const lens = M.perspective(lensFor(view.fov, aspect), aspect, 0.08, 700);
  const turned = (k) => ({ ...view, target: mix3(view.target, subject, k) });
  const inside = ({ eye, target }) => {
    const [x, y, z] = M.point(M.mul(lens, M.look(eye, target)), subject);
    return Math.abs(x) < 0.68 && Math.abs(y) < 0.62 && z < 1;
  };
  if (inside(view)) return view;
  let lo = 0, hi = 1;
  for (let i = 0; i < 12; i++) { const k = (lo + hi) / 2; if (inside(turned(k))) hi = k; else lo = k; }
  return turned(hi);
}

// Two keepers in one picture, or a keeper and the worm: look between them, and widen the lens until all are well inside,
// and above the controls.
function bothInFrame(view, subjects, aspect) {
  const middle = [0, 1, 2].map((k) => (Math.min(...subjects.map((p) => p[k])) + Math.max(...subjects.map((p) => p[k]))) / 2);
  view = keepInFrame(view, middle, aspect);
  const outside = (fov) => {
    const lens = M.mul(M.perspective(lensFor(fov, aspect), aspect, 0.08, 700), M.look(view.eye, view.target));
    return subjects.some((p) => { const [x, y, z] = M.point(lens, p); return Math.abs(x) > 0.78 || y > 0.8 || y < -0.6 || z > 1; });
  };
  let { fov } = view;
  while (fov < 1.5 && outside(fov)) fov += 0.02;
  return { ...view, fov };
}
