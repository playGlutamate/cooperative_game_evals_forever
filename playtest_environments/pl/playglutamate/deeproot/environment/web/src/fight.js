"use strict";
// The fight with the worm in a live game, made readable. The ground glows where it will strike, because the engine's rules
// leave no doubt about that: it charges at the place where somebody stood when the charge began, straight along one axis
// after the other. `../deeproot/engine.py` has these rules, and `tests/test_fight.py` compares.

const CLOSES = 9; // steps before a charge from which on the ring closes around whoever it will go for
const TOUCHED = 3; // seconds for which the camera stays where somebody has turned it

// The cells of the head on its way to `aim`, the first step first. It takes the longest way of the three first, and the first
// of them if two are as long.
function wormPath([x, y, z], aim, steps, [X, , Z], seal) {
  const at = [x, y, z], path = [];
  for (let k = 0; k < steps; k++) {
    const gaps = aim.map((a, i) => a - at[i]), axis = gaps.reduce((best, gap, i) => (Math.abs(gap) > Math.abs(gaps[best]) ? i : best), 0);
    if (!gaps[axis]) break;
    at[axis] += Math.sign(gaps[axis]);
    at[0] = clamp(at[0], 1, X - 2); at[1] = clamp(at[1], 2, seal - 2); at[2] = clamp(at[2], 1, Z - 2);
    path.push([...at]);
  }
  return path;
}

class Fight {
  constructor(live) {
    this.live = live; this.kick = 0; this.woke = -Infinity; this.numbers = [];
    this.edge = live.make("div", { id: "edge", ariaHidden: "true" });
    document.body.append(this.edge);
  }

  start() { this.kick = 0; this.woke = -Infinity; this.near = false; this.want = null; this.marks = []; this.of = -1; for (const n of this.numbers) n.remove(); this.numbers = []; $("worm").hidden = false; document.body.classList.remove("hunted"); }

  // What the worm is doing at a frame, how many steps are left of it, and whom or what it goes for.
  at(f) {
    const { film, rules } = this.live, frame = film.frames[f], head = frame.mobs?.find((m) => m.kind === "gnaw");
    if (!head || head.act === "sleep") return null;
    const turn = film.events.findLast((e) => e.frame <= f && e.kind === "boss" && ["circle", "charge", "stunned", "wake"].includes(e.name));
    if (!turn) return null;
    const phase = turn.name === "wake" ? "circle" : turn.name, left = rules.worm[phase] - (f - turn.frame), here = head.pos.map(Math.floor);
    return { phase, left, head, here, aim: phase === "charge" ? this.nearest(turn.frame) : null, frame: f };
  }

  // Whoever is nearer to the head, counted along the axes. That is who it charges at.
  nearest(f) {
    const { film } = this.live, frame = film.frames[f], before = film.frames[Math.max(0, f - 1)], head = (before.mobs ?? []).concat(frame.mobs ?? []).find((m) => m.kind === "gnaw"), all = [frame.player, ...(film.partner ? [film.partner.frames[f].player] : [])].map((p) => p.pos.map(Math.floor));
    if (!head) return all[0];
    const far = (p) => p.reduce((sum, v, k) => sum + Math.abs(v - Math.floor(head.pos[k])), 0);
    return all.reduce((best, p) => (far(p) < far(best) ? p : best));
  }

  // The floor on which somebody would stand who is wounded by a head at this height, or null.
  floor(x, y, z) {
    const { world } = this.live;
    for (let at = y + 1; at >= Math.max(1, y - 2); at--) if (x >= 0 && z >= 0 && x < world.X && z < world.Z && !world.solid(x, at, z) && world.solid(x, at - 1, z)) return at;
    return null;
  }

  // Every place on the ground that will be struck: where, how soon, and whether the head itself comes there.
  danger(now) {
    if (now.frame === this.of) return this.marks;
    this.of = now.frame; this.marks = [];
    const found = new Map(), { world } = this.live;
    const put = ([x, y, z], soon, heart) => {
      for (const [a, b] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const at = this.floor(x + a, y, z + b), key = `${x + a},${at},${z + b}`;
        if (at !== null && !found.has(key)) found.set(key, { cell: [x + a, at, z + b], soon, heart: heart && !a && !b });
      }
    };
    if (now.phase === "charge") {
      const path = wormPath(now.here, now.aim, now.left - 1, [world.X, world.Y, world.Z], SEAL);
      put(now.here, 0, true); path.forEach((cell, k) => put(cell, k + 1, true));
    } else if (now.phase === "circle") for (const m of this.live.film.frames[now.frame].mobs) if (m.kind.startsWith("gnaw")) put(m.pos.map(Math.floor), 0, false);
    this.marks = [...found.values()];
    return this.marks;
  }

  // Whether the ground glows under a place.
  struck([x, , z]) { return this.marks.some(({ cell }) => cell[0] === x && cell[2] === z); }

  // What a new frame brings: blows given and taken, the waking and the end.
  feel(f) {
    const { live } = this, { film, calm } = live, frame = film.frames[f], before = film.frames[f - 1], head = (at) => at?.mobs?.find((m) => m.kind === "gnaw");
    for (const e of frame.events ?? []) {
      if (e.kind === "hurt" && !e.player) this.pain = 1;
      if (e.kind === "hurt" && !e.player && e.name === "gnaw") this.kick = Math.max(this.kick, 1);
      if (e.kind !== "boss") { if (e.kind === "kill" && e.name === "gnaw") this.kick = 1.6; continue; }
      if (e.name === "wake") { this.woke = live.time; this.kick = 1.6; this.heart = head(frame)?.pos.map(Math.floor); if (!this.near) { this.near = true; live.manual.far = Math.max(live.manual.far, innerWidth < innerHeight ? 13 : 11); } }
      if (e.name === "stunned") this.kick = Math.max(this.kick, 0.7);
      if (e.name === "wounded") {
        const old = head(before), lost = old ? old.health - (head(frame)?.health ?? 0) : 0;
        if (lost > 0) this.number(add3(old.pos, [0, 1.8, 0]), lost, old.act === "stunned");
        if (!calm) this.kick = Math.max(this.kick, lost > 9 ? 0.5 : 0.25);
      }
    }
  }

  number(at, lost, twice) {
    const e = this.live.make("b", { className: `blow${twice ? " twice" : ""}`, textContent: `−${lost}`, ariaHidden: "true" });
    e.at = add3(at, [(this.numbers.length % 3) * 0.9 - 0.9, 0, 0]); e.age = 0; document.body.append(e); this.numbers.push(e);
  }

  advance(dt) {
    this.turn(dt);
    this.kick = Math.max(0, this.kick - dt * 2.6); this.pain = Math.max(0, (this.pain ?? 0) - dt * 1.8);
    for (const e of this.numbers) { e.age += dt; if (e.age > 1.3) e.remove(); }
    this.numbers = this.numbers.filter((e) => e.age <= 1.3);
  }

  // Keeps the worm in the picture: the camera goes to the far side of the keeper. Whoever turns it themselves is left alone.
  turn(dt) {
    const { live } = this, { manual } = live, f = Math.floor(live.timeline.frame(live.second)), now = this.at(f);
    if (this.turned !== undefined && Math.abs(manual.turn - this.turned) > 1e-6) this.touched = live.time;
    this.turned = manual.turn;
    if (!now || live.time - (this.touched ?? -Infinity) < TOUCHED) return;
    const { pos } = live.film.frames[f].player, dx = pos[0] - now.head.pos[0], dz = pos[2] - now.head.pos[2];
    if (Math.hypot(dx, dz) < 2.5) return;
    // A little to one side of the line, so that the keeper does not hide the worm, and where nothing else does.
    const line = Math.atan2(dx, dz), apart = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b)), clearNow = this.sees(manual.turn, pos, now.head.pos);
    const fair = (turn) => { const off = Math.abs(apart(turn, line)); return off > 0.2 && off < 1.15; };
    if (!fair(manual.turn) || !clearNow) {
      const ways = [0.55, -0.55, 0.95, -0.95, 0.3, -0.3].map((off) => line + off), clear = ways.filter((turn) => this.sees(turn, pos, now.head.pos));
      this.want = (clear.length ? clear : ways.slice(0, 2)).reduce((a, b) => (Math.abs(apart(a, manual.turn)) <= Math.abs(apart(b, manual.turn)) ? a : b));
    }
    if (this.want !== null && this.want !== undefined) {
      const off = apart(this.want, manual.turn);
      manual.turn += live.calm ? off : off * (1 - Math.exp(-dt * 4));
      if (Math.abs(off) < 0.05) this.want = null;
    }
    this.turned = manual.turn;
  }

  // Whether a camera on that side would have both in sight.
  sees(turn, pos, head) {
    const { world } = this.live, chest = add3(pos, [0, 1.2, 0]), way = [Math.sin(turn) * 0.83, 0.56, Math.cos(turn) * 0.83], back = world.reach(chest, add3(chest, way, 9)) - 0.5;
    if (back < 5) return false;
    const eye = add3(chest, way, back), to = add3(head, [0, 0.8, 0]);
    return world.reach(eye, to) > len3(sub3(to, eye)) - 1.6;
  }

  // Under the roof of the Rootworld: as far back and as high as there is room, looking a little towards the worm.
  under(view, player) {
    const { live } = this, { world, manual } = live, now = this.at(Math.floor(live.timeline.frame(live.second)));
    if (!now) { this.lean = this.eye = null; return view; }
    const gap = sub3(now.head.pos, player.pos), far = Math.hypot(gap[0], gap[2]), lean = far > 0.1 ? [gap[0] / far, 0, gap[2] / far].map((v) => v * Math.min(3, far * 0.3)) : [0, 0, 0];
    const chest = add3(player.pos, [0, 1.2, 0]);
    const room = [1.2, 0.95, 0.75, 0.6, 0.48, 0.36, 0.25].map((tilt) => {
      const way = [Math.sin(manual.turn) * Math.cos(tilt), Math.sin(tilt), Math.cos(manual.turn) * Math.cos(tilt)];
      return { tilt, back: Math.min(manual.far, world.reach(chest, add3(chest, way, manual.far)) - 0.5) };
    });
    // Looking from above shows the ground best, so it is worth a little distance.
    const best = room.reduce((a, b) => (b.back + Math.min(b.tilt, 0.75) * 9 > a.back + Math.min(a.tilt, 0.75) * 9 ? b : a)), soft = this.eye && !live.calm ? 0.1 : 1;
    this.eye = { tilt: mix(this.eye?.tilt ?? best.tilt, best.tilt, soft), back: Math.min(best.back, mix(this.eye?.back ?? best.back, best.back, soft)) };
    this.lean = mix3(this.lean ?? lean, lean, soft);
    const { tilt, back } = this.eye, way = [Math.sin(manual.turn) * Math.cos(tilt), Math.sin(tilt), Math.cos(manual.turn) * Math.cos(tilt)];
    return { ...view, eye: add3(chest, way, Math.max(2.5, back)), target: add3(chest, this.lean), fov: Math.max(view.fov, 1.05) };
  }

  // The camera trembles for a moment. Never for those who asked for calm pictures.
  shake(view) {
    if (this.live.calm || this.kick <= 0) return view;
    const t = this.live.time * 47, by = [Math.sin(t) * 0.16, Math.sin(t * 1.3 + 1) * 0.13, Math.cos(t * 0.9) * 0.16].map((v) => v * this.kick);
    return { ...view, eye: add3(view.eye, by), target: add3(view.target, by) };
  }

  // Light on the ground, a ring that closes, and a wave when the worm wakes.
  draw(boxes, f) {
    const now = this.at(f), { live } = this, { time, calm } = live, plain = layerOf("plain");
    const tile = ([x, y, z], tint, glow, size = 0.94, high = 0.04) => boxes.add(M.chain(M.move(x + 0.5, y + high, z + 0.5), M.scale(size, 0.05, size)), plain, plain, tint, glow);
    if (now) {
      const pulse = calm ? 0.8 : 0.72 + 0.28 * Math.sin(time * 7), marks = this.danger(now);
      if (now.phase === "charge") for (const { cell, soon, heart } of marks) {
        const run = calm ? 0 : Math.max(0, 1 - Math.abs(((time * 14) % 20) - soon) / 3);
        tile(cell, heart ? [1, 0.2, 0.3] : [0.78, 0.1, 0.26], (heart ? 1.5 : 0.55) * pulse + run * 1.6, heart ? 0.9 : 0.8);
      }
      if (now.phase === "circle") for (const { cell } of marks) tile(cell, [0.5, 0.1, 0.3], 0.22, 0.7);
      // Its way through the air, as a string of beads.
      if (now.phase === "charge") for (const [x, y, z] of wormPath(now.here, now.aim, now.left - 1, [live.world.X, live.world.Y, live.world.Z], SEAL)) boxes.add(M.chain(M.move(x + 0.5, y + 0.8, z + 0.5), M.scale(0.13, 0.13, 0.13)), plain, plain, [1, 0.3, 0.35], 2.4 * pulse);
      if (now.phase === "charge") this.ring(boxes, now.aim, 0.62, [1, 0.32, 0.3], 2.6);
      if (now.phase === "circle" && now.left <= CLOSES) this.ring(boxes, this.nearest(f), 0.62 + Math.max(0, now.left) * 0.24, [1, 0.62, 0.25], 1.8);
      if (now.phase === "stunned") this.dizzy(boxes, now);
    }
    const since = time - this.woke, { heart } = this;
    if (since < 2.4 && !calm && heart) {
      const r = since * 13, seen = new Set();
      for (let a = 0; a < 6.283; a += 0.7 / Math.max(1, r)) {
        const x = Math.floor(heart[0] + Math.sin(a) * r), z = Math.floor(heart[2] + Math.cos(a) * r), key = `${x},${z}`;
        if (seen.has(key) || seen.size > 220) continue;
        seen.add(key); const y = this.floor(x, heart[1] + 1, z) ?? this.floor(x, heart[1] - 2, z);
        if (y !== null) tile([x, y, z], [0.85, 0.2, 0.6], 2.4 * (1 - since / 2.4));
      }
    }
  }

  // Four corners on the ground around a place.
  ring(boxes, [x, y, z], r, tint, glow) {
    const plain = layerOf("plain"), long = 0.34 + r * 0.16;
    for (const [a, b] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) for (const flat of [0, 1])
      boxes.add(M.chain(M.move(x + 0.5 + a * (r - (flat ? long / 2 - 0.05 : 0)), y + 0.11, z + 0.5 + b * (r - (flat ? 0 : long / 2 - 0.05))), M.scale(flat ? long : 0.1, 0.07, flat ? 0.1 : long)), plain, plain, tint, glow);
  }

  // Sparks go round a head that lies still, fewer as the time runs out.
  dizzy(boxes, { head, left }) {
    const plain = layerOf("plain"), n = Math.ceil((left / this.live.rules.worm.stunned) * 8);
    for (let k = 0; k < n; k++) {
      const a = (k / 8) * 6.283 + (this.live.calm ? 0 : this.live.time * 2.4);
      boxes.add(M.chain(M.move(head.pos[0] + Math.sin(a) * 1.25, head.pos[1] + 2.1 + Math.sin(a * 2) * 0.1, head.pos[2] + Math.cos(a) * 1.25), M.rotY(a), M.rotX(0.8), M.scale(0.2, 0.2, 0.2)), plain, plain, [1, 0.82, 0.3], 3);
    }
  }

  // How strong it is, what it does and for how long.
  hud(f) {
    const { live } = this, { film } = live, now = this.at(f), box = $("worm"), open = film.frames[f].shell === "open", awake = f >= film.fight[0] && f < film.fight[1];
    box.classList.toggle("on", Boolean(now)); box.classList.toggle("open", open || now?.phase === "stunned");
    document.body.classList.toggle("hunted", awake);
    this.edge.style.setProperty("--pain", (live.calm ? Math.min(0.5, this.pain ?? 0) : this.pain ?? 0).toFixed(2));
    for (const e of this.numbers) { const { x, y } = live.onScreen(e.at); e.style.translate = `${x}px ${y - (live.calm ? 0 : e.age * 46)}px`; e.style.opacity = String(Math.min(1, (1.3 - e.age) * 2.5)); }
    if (!now) return;
    const full = live.rules.worm.health, does = { circle: `charges in ${Math.max(0, now.left)}`, charge: "charges", stunned: `lies stunned: ${Math.max(0, now.left)} left` }[now.phase];
    box.style.setProperty("--left", `${(now.head.health / full) * 100}%`);
    const words = `The Gnaw ${does}${open ? ". Shell open" : ""}`;
    if (box.firstElementChild.textContent !== words) box.firstElementChild.textContent = words;
  }

  // After a fall: what would have helped.
  advice(f) {
    const phase = this.at(f)?.phase ?? this.at(Math.max(0, f - 1))?.phase;
    return phase === "charge" ? "It strikes where the ground glows. Leave that ground at once, four blocks to the side." : "While it circles, its whole body wounds. Keep three blocks away, and strike when it lies stunned.";
  }
}

const HELPED = {
  husk: "Husks hunt at night, and cannot reach you three blocks down. A sword of stone fells one with four blows.", rootling: "Two blows of an iron sword fell a rootling. Turn to it before it comes from behind.",
  hunger: "Meat, berries and glowcaps feed you. Take some along before you go down.", fall: "A fall of more than three blocks hurts. Look down before you step.",
  ember: "Ember burns as long as you stand in it. Walk around the glowing pools.", blight: "The air below wounds whoever does not wear all three pieces of iron.",
};
