"use strict";
// Bodies made of boxes. Every creature is an original design, posed by code from what the film says it does.

const FLOATS = 20;

class Boxes {
  constructor(limit) { this.data = new Float32Array(limit * FLOATS); this.limit = limit; this.count = 0; }
  clear() { this.count = 0; }
  // `m` places a cube of side 1 around its centre. `glow` adds light of its own.
  add(m, front, side, tint, glow = 0, uvScale = 1, uvShift = 0) {
    if (this.count >= this.limit) return;
    const d = this.data, at = this.count++ * FLOATS;
    for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) d[at + r * 4 + c] = m[c * 4 + r];
    d[at + 12] = tint[0]; d[at + 13] = tint[1]; d[at + 14] = tint[2]; d[at + 15] = glow;
    d[at + 16] = front; d[at + 17] = side; d[at + 18] = uvScale; d[at + 19] = uvShift;
  }
}

const TINT = {
  white: [1, 1, 1], teal: [0.22, 0.6, 0.6], deep: [0.15, 0.36, 0.4], scarf: [1, 0.52, 0.2], skin: [0.98, 0.8, 0.65],
  boot: [0.42, 0.27, 0.24], leaf: [0.55, 0.9, 0.36], iron: [0.94, 0.88, 0.84], wood: [0.62, 0.42, 0.3], stone: [0.66, 0.69, 0.74],
  crystal: [0.6, 0.98, 0.95], gold: [1, 0.78, 0.36], moss: [0.5, 0.66, 0.42], rot: [0.5, 0.24, 0.42], hot: [1, 0.35, 0.62],
};

// The first keeper has two leaves on the hood, the second a bud, so that colour is not the only difference.
const OUTFITS = [
  { hood: TINT.teal, belt: TINT.deep, scarf: TINT.scarf, tail: [1, 0.72, 0.42] },
  { hood: [0.86, 0.34, 0.3], belt: [0.5, 0.2, 0.26], scarf: [0.98, 0.86, 0.5], tail: [1, 0.95, 0.74], bud: true },
];

// Which method draws which creature.
const CREATURES = {
  puffling: "puffling", husk: "husk", rootling: "rootling", glowmoth: "moth", gnaw: "gnaw", gnaw_segment: "segment",
};

class Actors {
  constructor(boxes) {
    this.boxes = boxes;
    this.layer = Object.fromEntries(LAYERS.map((name, i) => [name, i]));
  }

  // One box: its centre, its size, its colour, and optionally a face for the front.
  box(m, [x, y, z], [w, h, d], tint, { front, side = "plain", glow = 0, flash = 0 } = {}) {
    const placed = M.mul(m, [w, 0, 0, 0, 0, h, 0, 0, 0, 0, d, 0, x, y, z, 1]);
    const colour = flash ? mix3(tint, [1, 0.25, 0.25], flash) : tint;
    this.boxes.add(placed, this.layer[front ?? side], this.layer[side], colour, glow + flash * 0.5);
  }

  // The keeper: a small gardener with a hood, a scarf in the wind and a sprout on the head.
  keeper(p, time, beat, { hood, belt, scarf, tail, bud } = OUTFITS[0]) {
    const { act } = p, walk = p.moving && act !== "sleep";
    const stride = p.walked * 2.6, swing = walk ? Math.sin(stride) * 0.85 : 0, bob = walk ? Math.abs(Math.cos(stride)) * 0.06 : Math.sin(time * 2) * 0.012;
    const flash = act === "hurt" ? 0.6 : 0, opt = { flash };
    let root = M.chain(M.move(p.pos[0], p.pos[1] + bob, p.pos[2]), M.rotY((p.yaw * Math.PI) / 180));
    if (act === "sleep") root = M.chain(root, M.move(0, 0.22, 0.6), M.rotX(-Math.PI / 2));
    if (act === "dead") root = M.chain(root, M.move(0, 0.2, 0), M.rotZ(1.45));
    root = M.chain(root, M.rotX(walk ? 0.09 : 0), M.scale(0.95, 0.95, 0.95));

    for (const side of [-1, 1]) {
      const leg = M.chain(root, M.move(side * 0.13, 0.46, 0), M.rotX(-side * swing));
      this.box(leg, [0, -0.17, 0], [0.19, 0.34, 0.21], belt, opt);
      this.box(leg, [0, -0.38, 0.03], [0.22, 0.16, 0.3], TINT.boot, opt);
    }
    this.box(root, [0, 0.68, 0], [0.5, 0.46, 0.32], hood, { side: "weave", ...opt });
    this.box(root, [0, 0.47, 0], [0.56, 0.12, 0.38], belt, { side: "weave", ...opt });
    this.box(root, [0, 0.55, 0.0], [0.53, 0.06, 0.35], TINT.boot, opt);
    if (p.armoured) {
      this.box(root, [0, 0.73, 0.05], [0.44, 0.32, 0.32], TINT.iron, { side: "armour", ...opt });
      for (const s of [-1, 1]) this.box(root, [s * 0.32, 0.9, 0], [0.24, 0.16, 0.34], TINT.iron, { side: "armour", ...opt });
    }

    const grip = act === "hold";
    const swingArm = { mine: 1, attack: 1, place: 0.6, plant: 0.6, eat: 0.8, craft: 0.7 }[act] ?? 0;
    const hit = swingArm ? Math.sin(beat * Math.PI * 2) * 0.75 + 1.35 : 0;
    for (const side of [-1, 1]) {
      const raise = grip ? 1.75 + Math.sin(time * 14 + side) * 0.05 : side === -1 && swingArm ? hit * swingArm : act === "craft" ? 0.9 + Math.sin(time * 9) * 0.2 : side * swing * 0.8;
      const arm = M.chain(root, M.move(side * 0.34, 0.86, 0), M.rotZ(side * 0.1), M.rotX(-raise));
      this.box(arm, [0, -0.15, 0], [0.18, 0.36, 0.2], hood, { side: "weave", ...opt });
      this.box(arm, [0, -0.37, 0], [0.16, 0.12, 0.18], TINT.skin, opt);
      if (side === -1 && p.held && act !== "sleep") this.held(M.chain(arm, M.move(0, -0.4, 0.05), M.rotX(1.25)), p.held);
    }

    const head = M.chain(root, M.move(0, 0.96, 0), M.rotX(clamp((-p.pitch * Math.PI) / 180, -0.7, 0.7) * 0.7));
    this.box(head, [0, 0.3, 0], [0.64, 0.58, 0.58], [0.86, 0.85, 0.85], { front: "keeper_face", side: "weave", ...opt });
    this.box(head, [0, 0.31, -0.02], [0.69, 0.63, 0.55], hood, { side: "weave", ...opt });
    this.box(head, [0, 0.55, -0.3], [0.36, 0.26, 0.16], hood, { side: "weave", ...opt });
    const nod = Math.sin(time * 2.4 + stride) * 0.12;
    const stem = M.chain(head, M.move(0, 0.62, 0), M.rotX(nod), M.rotZ(nod * 0.7));
    this.box(stem, [0, 0.1, 0], [0.05, 0.2, 0.05], TINT.leaf, { glow: 0.1 });
    if (bud) { this.box(stem, [0, 0.27, 0], [0.19, 0.19, 0.19], TINT.hot, { glow: 0.5 }); this.box(stem, [0, 0.18, 0], [0.23, 0.06, 0.23], TINT.leaf, { glow: 0.1 }); }
    else for (const s of [-1, 1]) {
      const leaf = M.chain(stem, M.move(0, 0.19, 0), M.rotZ(s * (0.95 + nod)));
      this.box(leaf, [0, 0.14, 0], [0.13, 0.25, 0.04], TINT.leaf, { glow: 0.14 });
    }
    // The scarf: a ring, then links that lag behind each other.
    this.box(root, [0, 0.95, 0.01], [0.52, 0.13, 0.42], scarf, { side: "weave", ...opt });
    let link = M.chain(root, M.move(0.13, 0.95, -0.2), M.rotX(walk ? 1.05 : 0.25));
    for (let i = 0; i < 4; i++) {
      link = M.chain(link, M.rotX(Math.sin(time * (walk ? 9 : 2.2) - i * 1.1) * (walk ? 0.28 : 0.09)));
      this.box(link, [0, -0.09, 0], [0.17 - i * 0.012, 0.2, 0.05], i % 2 ? tail : scarf, { side: "weave" });
      link = M.chain(link, M.move(0, -0.175, 0));
    }
  }

  // Light that runs from `a` to `b` in an arc: the heartroot's strength, passing through the one who holds it.
  stream(a, b, time, lift) {
    const d = sub3(b, a), count = Math.min(90, Math.ceil(len3(d) / 0.24));
    for (let i = 0; i <= count; i++) {
      const u = i / count, pulse = Math.max(0, Math.sin(u * len3(d) * 1.6 - time * 11)) ** 3, size = 0.07 + pulse * 0.13;
      const at = add3(add3(a, d, u), [Math.sin(time * 5 + u * 13) * 0.07, Math.sin(u * Math.PI) * lift + Math.cos(time * 4 + u * 11) * 0.07, 0]);
      this.box(M.chain(M.move(...at), M.rotY(time * 3 + i), M.rotX(i)), [0, 0, 0], [size, size, size], mix3([1, 0.5, 0.72], [1, 0.9, 0.6], pulse), { glow: 1.6 + pulse * 3 });
    }
  }

  held(m, name) {
    const metal = TINT[Object.keys(METAL).find((k) => name.startsWith(k))] ?? TINT.gold;
    if (/pick/.test(name)) {
      this.box(m, [0, 0.22, 0], [0.06, 0.72, 0.06], TINT.wood);
      this.box(m, [0, 0.56, 0], [0.08, 0.1, 0.42], metal, { side: "blade" });
      for (const s of [-1, 1]) this.box(M.chain(m, M.move(0, 0.5, s * 0.25), M.rotX(s * 0.7)), [0, 0, 0], [0.07, 0.09, 0.2], metal, { side: "blade" });
    } else if (/axe|hoe/.test(name)) {
      this.box(m, [0, 0.22, 0], [0.06, 0.7, 0.06], TINT.wood);
      this.box(m, [0, 0.48, 0.13], [0.08, 0.26, 0.22], metal, { side: "blade" });
    } else if (/sword|spear|shovel/.test(name)) {
      this.box(m, [0, 0.0, 0], [0.06, 0.22, 0.06], TINT.wood);
      this.box(m, [0, 0.12, 0], [0.09, 0.06, 0.26], TINT.gold);
      this.box(m, [0, 0.47, 0], [0.05, 0.66, 0.12], metal, { side: "blade", glow: /iron|crystal/.test(name) ? 0.12 : 0 });
    } else if (/torch|lantern/.test(name)) {
      this.box(m, [0, 0.12, 0], [0.08, 0.42, 0.08], TINT.wood);
      this.box(m, [0, 0.36, 0], [0.12, 0.12, 0.12], TINT.gold, { glow: 5 });
    } else if (/meat|berry$|coal$|ingot/.test(name)) {
      this.box(M.chain(m, M.rotX(0.4)), [0, 0.1, 0], [0.16, 0.2, 0.14], name === "ingot" ? TINT.iron : name === "coal" ? [0.28, 0.27, 0.34] : [0.8, 0.4, 0.36]);
    } else if (/seed|heart/.test(name)) {
      this.box(M.chain(m, M.rotX(0.6)), [0, 0.12, 0], [0.2, 0.26, 0.2], TINT.hot, { glow: 2.2 });
    } else {
      const look = blockLook(name), side = look.side ?? "plain";
      this.box(m, [0, 0.12, 0], [0.26, 0.26, 0.26], TINT.white, { side });
    }
  }

  creature(mob, time) {
    const kind = mob.kind ?? "", phase = time * 1 + mob.id * 1.7;
    const flash = mob.act === "hurt" ? 0.75 : 0;
    let root = M.chain(M.move(...mob.pos), M.rotY((mob.yaw * Math.PI) / 180));
    if (mob.act === "dead") root = M.chain(root, M.move(0, 0.15, 0), M.rotX(-1.4));
    // An unknown kind walks as a husk.
    this[CREATURES[kind] ?? "husk"](root, mob, phase, flash);
  }

  // A walking hollow trunk: long arms, antlers of twig, two burning slits.
  husk(root, mob, phase, flash) {
    const opt = { side: "bark", flash }, walk = mob.act === "walk" ? Math.sin(phase * 6) : 0, reach = mob.act === "attack" ? 1.6 : 0.35;
    const lean = M.chain(root, M.rotX(0.14), M.rotZ(walk * 0.06));
    for (const s of [-1, 1]) {
      const leg = M.chain(root, M.move(s * 0.16, 0.62, 0), M.rotX(s * walk * 0.6));
      this.box(leg, [0, -0.3, 0], [0.18, 0.62, 0.2], TINT.wood, opt);
    }
    this.box(lean, [0, 0.98, 0], [0.56, 0.78, 0.4], TINT.wood, opt);
    this.box(lean, [0, 1.12, -0.22], [0.42, 0.34, 0.14], TINT.moss, { side: "leaves", flash });
    for (const s of [-1, 1]) {
      const arm = M.chain(lean, M.move(s * 0.36, 1.26, 0), M.rotX(-reach - s * walk * 0.4 - (mob.act === "attack" ? Math.sin(phase * 14) * 0.5 : 0)));
      this.box(arm, [0, -0.32, 0], [0.15, 0.72, 0.16], TINT.wood, opt);
      for (const t of [-0.05, 0.05]) this.box(arm, [t, -0.76, 0.02], [0.04, 0.2, 0.05], [0.4, 0.26, 0.22], opt);
    }
    const head = M.chain(lean, M.move(0, 1.4, 0.06), M.rotZ(Math.sin(phase * 1.3) * 0.08));
    this.box(head, [0, 0.22, 0], [0.5, 0.48, 0.46], TINT.wood, { front: "husk_face", side: "bark", flash });
    for (const s of [-1, 1]) {
      const twig = M.chain(head, M.move(s * 0.18, 0.44, 0), M.rotZ(-s * 0.45));
      this.box(twig, [0, 0.18, 0], [0.06, 0.4, 0.06], TINT.wood, opt);
      this.box(M.chain(twig, M.move(0, 0.24, 0), M.rotZ(s * 0.95)), [0, 0.11, 0], [0.045, 0.24, 0.045], TINT.wood, opt);
      this.box(twig, [0, 0.4, 0], [0.13, 0.09, 0.09], [0.95, 0.45, 0.25], { side: "leaves", flash });
    }
  }

  // A knot of root on six legs.
  rootling(root, mob, phase, flash) {
    const opt = { side: "bark", flash }, dark = [0.5, 0.4, 0.56], leap = mob.act === "attack" ? Math.abs(Math.sin(phase * 9)) * 0.25 : 0;
    this.box(root, [0, 0.45 + leap, 0.05], [0.56, 0.44, 0.6], dark, { front: "rootling_face", ...opt });
    this.box(root, [0, 0.72 + leap, -0.05], [0.34, 0.14, 0.4], [0.4, 0.75, 0.62], { side: "moss", flash });
    for (let i = 0; i < 3; i++) this.box(M.chain(root, M.move((i - 1) * 0.16, 0.76 + leap, -0.12), M.rotX(-0.5 + Math.sin(phase * 4 + i) * 0.2)), [0, 0.14, 0], [0.05, 0.3, 0.05], dark, opt);
    for (let i = 0; i < 6; i++) {
      const s = i % 2 ? 1 : -1, z = ((i >> 1) - 1) * 0.26, step = mob.act === "idle" ? 0 : Math.sin(phase * 13 + i * 2.1) * 0.45;
      const leg = M.chain(root, M.move(s * 0.24, 0.42 + leap, z), M.rotZ(s * 1.0), M.rotX(step));
      this.box(leg, [0, -0.14, 0], [0.08, 0.32, 0.08], dark, opt);
      this.box(M.chain(leg, M.move(0, -0.28, 0), M.rotZ(-s * 0.95)), [0, -0.13, 0], [0.06, 0.3, 0.06], dark, opt);
    }
  }

  moth(root, mob, phase, flash) {
    const body = M.chain(root, M.move(Math.sin(phase * 1.3) * 0.15, 0.5 + Math.sin(phase * 2.1) * 0.15, 0));
    this.box(body, [0, 0, 0], [0.12, 0.13, 0.32], [0.75, 1, 0.9], { glow: 2.2, flash });
    for (const s of [-1, 1]) {
      const wing = M.chain(body, M.rotZ(s * (0.35 + Math.sin(phase * 16) * 0.75)));
      this.box(wing, [s * 0.22, 0, 0.05], [0.34, 0.03, 0.26], [0.5, 0.95, 0.95], { glow: 0.9, flash });
      this.box(wing, [s * 0.17, 0, -0.14], [0.22, 0.03, 0.18], [0.85, 0.7, 1], { glow: 0.7, flash });
      this.box(M.chain(body, M.move(s * 0.04, 0.05, 0.16), M.rotX(0.7), M.rotZ(-s * 0.4)), [0, 0.09, 0], [0.02, 0.18, 0.02], [0.8, 1, 0.9], { glow: 1 });
    }
  }

  // A round ball of fluff that hops. A leaf for a tail.
  puffling(root, mob, phase, flash) {
    const hop = mob.act === "walk" ? Math.abs(Math.sin(phase * 5)) : 0, squash = 1 - 0.12 * (hop > 0 ? 1 - hop : Math.sin(phase * 1.6) * 0.15);
    const body = M.chain(root, M.move(0, hop * 0.22, 0), M.scale(2 - squash, squash, 2 - squash)), opt = { side: "fluff", flash };
    this.box(body, [0, 0.42, 0], [0.7, 0.6, 0.7], [1, 0.95, 0.86], { front: "puff_face", ...opt });
    this.box(body, [0, 0.42, -0.02], [0.8, 0.42, 0.56], [0.98, 0.9, 0.8], opt);
    this.box(body, [0, 0.74, -0.02], [0.46, 0.14, 0.46], [1, 0.97, 0.9], opt);
    for (const s of [-1, 1]) {
      this.box(M.chain(body, M.move(s * 0.2, 0.78, 0.02), M.rotZ(-s * (0.3 + hop * 0.5))), [0, 0.13, 0], [0.13, 0.3, 0.08], [1, 0.84, 0.76], opt);
      this.box(root, [s * 0.17, 0.05 + hop * 0.12, 0.08], [0.16, 0.1, 0.24], [0.95, 0.66, 0.4], { flash });
    }
    this.box(M.chain(body, M.move(0, 0.5, -0.36), M.rotX(-0.8 + Math.sin(phase * 3) * 0.2)), [0, 0.12, 0], [0.16, 0.3, 0.04], TINT.leaf, { flash });
  }

  // The Gnaw: a worm that eats the roots. Plated head, a burning gullet and four jaws that open to strike.
  gnaw(root, mob, phase, flash) {
    const stunned = mob.act === "stunned", asleep = mob.act === "sleep";
    const gape = mob.act === "charge" ? 0.95 + Math.sin(phase * 18) * 0.12 : stunned ? 0.7 : asleep ? 0.05 : 0.4 + Math.sin(phase * 4) * 0.15;
    const plate = [0.62, 0.42, 0.6], head = M.chain(root, M.move(0, 0.62 + (stunned ? -0.12 : 0), 0), M.rotX(stunned ? 0.35 : Math.sin(phase * 2) * 0.06), M.rotZ(stunned ? Math.sin(phase * 5) * 0.18 : 0));
    this.box(head, [0, 0, -0.1], [1.42, 1.42, 1.2], plate, { front: "gullet", side: "shell", flash });
    this.box(head, [0, 0, -0.3], [1.66, 1.1, 0.8], plate, { side: "shell", flash });
    this.box(head, [0, 0, -0.3], [1.1, 1.66, 0.8], plate, { side: "shell", flash });
    for (let i = 0; i < 4; i++) {
      const jaw = M.chain(head, M.rotZ((i * Math.PI) / 2 + Math.PI / 4), M.move(0, 0.72, 0.42), M.rotX(-gape));
      this.box(jaw, [0, 0, 0.34], [0.62, 0.24, 0.8], [0.74, 0.5, 0.62], { side: "shell", flash });
      this.box(jaw, [0, -0.1, 0.82], [0.26, 0.16, 0.34], [0.96, 0.9, 0.78], { side: "blade", flash });
      for (const s of [-1, 1]) this.box(jaw, [s * 0.22, -0.16, 0.45], [0.1, 0.16, 0.1], [0.96, 0.9, 0.78], { flash });
    }
    for (const s of [-1, 1]) for (const y of [0.2, 0.52]) this.box(head, [s * (0.86 - y * 0.25), y, 0.06], [0.14, 0.14, 0.16], TINT.hot, { glow: stunned || asleep ? 0.2 : 2.6 });
    for (let i = 0; i < 3; i++) this.box(M.chain(head, M.move(0, 0.8, -0.05 - i * 0.28), M.rotX(-0.5)), [0, 0.2, 0], [0.16, 0.5 - i * 0.08, 0.16], [0.9, 0.7, 0.72], { side: "blade", flash });
    if (mob.open) this.box(head, [0, 0, -0.62], [1.34, 1.34, 0.3], [1, 0.38, 0.3], { glow: 0.9 + Math.sin(phase * 9) * 0.3 });
    if (stunned) for (let i = 0; i < 5; i++) { const a = phase * 3 + (i * Math.PI * 2) / 5; this.box(root, [Math.cos(a) * 0.9, 1.75 + Math.sin(a * 2) * 0.08, Math.sin(a) * 0.9], [0.12, 0.12, 0.12], TINT.gold, { glow: 3 }); }
  }

  segment(root, mob, phase, flash) {
    const swell = 1 + Math.sin(phase * 3 - mob.id * 1.9) * 0.05, body = M.chain(root, M.move(0, 0.56, 0), M.scale(swell, swell, 1)), plate = [0.56, 0.38, 0.56];
    if (mob.open) {
      // The shell stands open: the plates move apart, and what is under them glows.
      this.box(body, [0, 0, 0], [0.96, 0.96, 1.08], [1, 0.26, 0.3], { glow: 1.15 + Math.sin(phase * 9 - mob.id) * 0.3 });
      for (const s of [-1, 1]) {
        this.box(body, [s * 0.78, 0, 0], [0.26, 0.96, 0.98], plate, { side: "shell", flash });
        this.box(body, [0, s * 0.78, 0], [0.96, 0.26, 0.98], plate, { side: "shell", flash });
      }
    } else {
      this.box(body, [0, 0, 0], [1.3, 0.96, 0.98], plate, { side: "shell", flash });
      this.box(body, [0, 0, 0], [0.96, 1.3, 0.98], plate, { side: "shell", flash });
      this.box(body, [0, 0, 0], [1.12, 1.12, 1.08], [0.4, 0.24, 0.42], { side: "bark", flash });
    }
    for (const s of [-1, 1]) {
      this.box(M.chain(body, M.move(s * 0.62, -0.2, 0), M.rotZ(s * 0.7)), [0, -0.2, 0], [0.12, 0.46, 0.14], [0.9, 0.7, 0.72], { side: "blade", flash });
      this.box(body, [s * 0.66, 0.12, 0], [0.06, 0.14, 0.4], TINT.hot, { glow: mob.act === "stunned" ? 0.15 : 1.5 });
    }
    this.box(M.chain(body, M.move(0, 0.62, 0), M.rotX(-0.5)), [0, 0.16, 0], [0.14, 0.4, 0.14], [0.9, 0.7, 0.72], { side: "blade", flash });
  }
}
