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
  keeper(p, time, beat) {
    const { act } = p, walk = p.moving && act !== "sleep";
    const stride = p.walked * 2.6, swing = walk ? Math.sin(stride) * 0.85 : 0, bob = walk ? Math.abs(Math.cos(stride)) * 0.06 : Math.sin(time * 2) * 0.012;
    const flash = act === "hurt" ? 0.6 : 0, opt = { flash };
    let root = M.chain(M.move(p.pos[0], p.pos[1] + bob, p.pos[2]), M.rotY((p.yaw * Math.PI) / 180));
    if (act === "sleep") root = M.chain(root, M.move(0, 0.22, 0.6), M.rotX(-Math.PI / 2));
    if (act === "dead") root = M.chain(root, M.move(0, 0.2, 0), M.rotZ(1.45));
    root = M.chain(root, M.rotX(walk ? 0.09 : 0), M.scale(0.95, 0.95, 0.95));

    for (const side of [-1, 1]) {
      const leg = M.chain(root, M.move(side * 0.13, 0.46, 0), M.rotX(-side * swing));
      this.box(leg, [0, -0.17, 0], [0.19, 0.34, 0.21], TINT.deep, opt);
      this.box(leg, [0, -0.38, 0.03], [0.22, 0.16, 0.3], TINT.boot, opt);
    }
    this.box(root, [0, 0.68, 0], [0.5, 0.46, 0.32], TINT.teal, { side: "weave", ...opt });
    this.box(root, [0, 0.47, 0], [0.56, 0.12, 0.38], TINT.deep, { side: "weave", ...opt });
    this.box(root, [0, 0.55, 0.0], [0.53, 0.06, 0.35], TINT.boot, opt);
    if (p.armoured) {
      this.box(root, [0, 0.73, 0.05], [0.44, 0.32, 0.32], TINT.iron, { side: "armour", ...opt });
      for (const s of [-1, 1]) this.box(root, [s * 0.32, 0.9, 0], [0.24, 0.16, 0.34], TINT.iron, { side: "armour", ...opt });
    }

    const swingArm = { mine: 1, attack: 1, place: 0.6, craft: 0.7 }[act] ?? 0;
    const hit = swingArm ? Math.sin(beat * Math.PI * 2) * 0.75 + 1.35 : 0;
    for (const side of [-1, 1]) {
      const raise = side === -1 && swingArm ? hit * swingArm : act === "craft" ? 0.9 + Math.sin(time * 9) * 0.2 : side * swing * 0.8;
      const arm = M.chain(root, M.move(side * 0.34, 0.86, 0), M.rotZ(side * 0.1), M.rotX(-raise));
      this.box(arm, [0, -0.15, 0], [0.18, 0.36, 0.2], TINT.teal, { side: "weave", ...opt });
      this.box(arm, [0, -0.37, 0], [0.16, 0.12, 0.18], TINT.skin, opt);
      if (side === -1 && p.held && act !== "sleep") this.held(M.chain(arm, M.move(0, -0.4, 0.05), M.rotX(1.25)), p.held);
    }

    const head = M.chain(root, M.move(0, 0.96, 0), M.rotX(clamp((-p.pitch * Math.PI) / 180, -0.7, 0.7) * 0.7));
    this.box(head, [0, 0.3, 0], [0.64, 0.58, 0.58], TINT.white, { front: "keeper_face", side: "weave", ...opt });
    this.box(head, [0, 0.31, -0.02], [0.69, 0.63, 0.55], TINT.teal, { side: "weave", ...opt });
    this.box(head, [0, 0.55, -0.3], [0.36, 0.26, 0.16], TINT.teal, { side: "weave", ...opt });
    const nod = Math.sin(time * 2.4 + stride) * 0.12;
    const stem = M.chain(head, M.move(0, 0.62, 0), M.rotX(nod), M.rotZ(nod * 0.7));
    this.box(stem, [0, 0.1, 0], [0.05, 0.2, 0.05], TINT.leaf, { glow: 0.1 });
    for (const s of [-1, 1]) {
      const leaf = M.chain(stem, M.move(0, 0.19, 0), M.rotZ(s * (0.95 + nod)));
      this.box(leaf, [0, 0.14, 0], [0.13, 0.25, 0.04], TINT.leaf, { glow: 0.14 });
    }
    // The scarf: a ring, then links that lag behind each other.
    this.box(root, [0, 0.95, 0.01], [0.52, 0.13, 0.42], TINT.scarf, { side: "weave", ...opt });
    let link = M.chain(root, M.move(0.13, 0.95, -0.2), M.rotX(walk ? 1.05 : 0.25));
    for (let i = 0; i < 4; i++) {
      link = M.chain(link, M.rotX(Math.sin(time * (walk ? 9 : 2.2) - i * 1.1) * (walk ? 0.28 : 0.09)));
      this.box(link, [0, -0.09, 0], [0.17 - i * 0.012, 0.2, 0.05], i % 2 ? [1, 0.72, 0.42] : TINT.scarf, { side: "weave" });
      link = M.chain(link, M.move(0, -0.175, 0));
    }
  }

  held(m, name) {
    const metal = TINT[Object.keys(METAL).find((k) => name.startsWith(k))] ?? TINT.gold;
    if (/pickaxe/.test(name)) {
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
    if (/heart|boss|king|queen|rot|maw/.test(kind)) { this.boss(root, mob, phase, flash); return; }
    if (mob.act === "dead") root = M.chain(root, M.move(0, 0.15, 0), M.rotX(-1.4));
    if (/mite|grub|spider|crawl|bug|beetle/.test(kind)) this.mite(root, mob, phase, flash);
    else if (/wisp|bat|fly|moth|spark|spirit/.test(kind)) this.wisp(root, mob, phase, flash);
    else if (/deer|cow|pig|sheep|boar|hare|snail|goat|hen|bird/.test(kind)) this.grazer(root, mob, phase, flash);
    else this.husk(root, mob, phase, flash);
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

  mite(root, mob, phase, flash) {
    const opt = { side: "bark", flash }, dark = [0.42, 0.34, 0.56];
    [[0, 0.34, 0.3, 0.4], [0, 0.4, 0, 0.52], [0, 0.34, -0.32, 0.42]].forEach(([x, y, z, w], i) => {
      this.box(root, [x, y + Math.sin(phase * 5 + i) * 0.02, z], [w, w * 0.75, 0.34], dark, { front: i ? "bark" : "mite_face", ...opt });
      if (i) this.box(root, [0, y + w * 0.4, z], [0.1, 0.08, 0.1], [0.5, 1, 0.94], { glow: 2.4 });
    });
    for (let i = 0; i < 6; i++) {
      const s = i % 2 ? 1 : -1, z = ((i >> 1) - 1) * 0.28;
      const leg = M.chain(root, M.move(s * 0.22, 0.34, z), M.rotZ(s * 0.9), M.rotX(Math.sin(phase * 12 + i * 2) * 0.4));
      this.box(leg, [0, -0.2, 0], [0.06, 0.42, 0.06], dark, opt);
    }
  }

  wisp(root, mob, phase, flash) {
    const core = M.chain(root, M.move(0, 1 + Math.sin(phase * 2) * 0.15, 0), M.rotY(phase), M.rotX(phase * 0.7));
    this.box(core, [0, 0, 0], [0.3, 0.3, 0.3], [0.6, 1, 0.95], { glow: 3.5, flash });
    for (let i = 0; i < 5; i++) {
      const a = phase * 1.6 + (i * Math.PI * 2) / 5;
      this.box(root, [Math.cos(a) * 0.5, 1 + Math.sin(a * 2 + i) * 0.25, Math.sin(a) * 0.5], [0.1, 0.1, 0.1], [0.4, 0.8, 0.9], { glow: 1.4 });
    }
  }

  // Peaceful animals: a round body, short legs, a leaf for a tail.
  grazer(root, mob, phase, flash) {
    const cream = [0.96, 0.88, 0.78], opt = { flash }, walk = mob.act === "walk" ? Math.sin(phase * 7) * 0.5 : 0;
    for (let i = 0; i < 4; i++) {
      const leg = M.chain(root, M.move(i % 2 ? 0.17 : -0.17, 0.32, i > 1 ? 0.22 : -0.22), M.rotX((i === 0 || i === 3 ? 1 : -1) * walk));
      this.box(leg, [0, -0.15, 0], [0.13, 0.32, 0.13], TINT.boot, opt);
    }
    this.box(root, [0, 0.55, 0], [0.56, 0.48, 0.8], cream, opt);
    this.box(root, [0, 0.84, 0], [0.4, 0.12, 0.6], TINT.moss, { side: "grass_top", flash });
    this.box(root, [0, 0.78, 0.48], [0.36, 0.36, 0.34], cream, opt);
    for (const s of [-1, 1]) this.box(root, [s * 0.1, 0.82, 0.66], [0.06, 0.09, 0.02], [0.15, 0.1, 0.16], opt);
  }

  // The blight heart: a caged eye that beats, held up by roots and circled by shards.
  boss(root, mob, phase, flash) {
    const dying = mob.act === "dead", hurt = 1 - (mob.health ?? 1) / (mob.full || Math.max(mob.health, 1));
    const beat = 1 + Math.pow(Math.max(0, Math.sin(phase * (3 + hurt * 4))), 6) * 0.12, size = dying ? 0.75 : beat;
    const body = M.chain(root, M.move(0, (dying ? 0.9 : 1.75) + Math.sin(phase * 1.4) * 0.12, 0), M.rotX(dying ? 0.5 : 0), M.scale(size, size, size));
    this.box(body, [0, 0, 0], [1.7, 1.6, 1.5], [1, 1, 1], { front: "boss_face", side: "blight", flash, glow: dying ? 0 : 0.05 });
    this.box(body, [0, 0.86, -0.1], [1.2, 0.4, 1.1], [1, 1, 1], { side: "blight", flash });
    this.box(body, [0, -0.86, 0], [1.1, 0.4, 1.0], [0.8, 0.7, 0.9], { side: "root", flash });
    for (const s of [-1, 1]) for (const t of [-1, 1]) this.box(body, [s * 0.86, 0, t * 0.7], [0.26, 1.9, 0.26], [0.75, 0.6, 0.8], { side: "root", flash });
    for (let i = 0; i < 5; i++) {
      const horn = M.chain(body, M.rotZ((i - 2) * 0.5), M.move(0, 1.05, -0.1));
      this.box(horn, [0, 0.35, 0], [0.18, 0.75, 0.18], [0.7, 0.5, 0.7], { side: "root", flash });
      this.box(horn, [0, 0.8, 0], [0.1, 0.24, 0.1], TINT.hot, { glow: dying ? 0 : 2.4 });
    }
    for (let i = 0; i < 6; i++) {
      const a = (i * Math.PI) / 3 + 0.5, lift = mob.act === "attack" && i < 2 ? 0.9 : 0;
      const hip = M.chain(root, M.rotY(a), M.move(0, dying ? 0.6 : 1.3, 0.75), M.rotX(-0.95 - lift + Math.sin(phase * 3 + i * 2) * 0.14));
      this.box(hip, [0, 0, 0.5], [0.28, 0.28, 1.15], [0.75, 0.6, 0.85], { side: "root", flash });
      const knee = M.chain(hip, M.move(0, 0, 1.02), M.rotX(dying ? 1.4 : 2.05));
      this.box(knee, [0, 0, 0.75], [0.2, 0.2, 1.6], [0.65, 0.5, 0.75], { side: "root", flash });
    }
    if (dying) return;
    for (let i = 0; i < 9; i++) {
      const a = phase * 0.9 + (i * Math.PI * 2) / 9, wide = 2 + Math.sin(phase + i) * 0.25;
      const shard = M.chain(root, M.move(Math.cos(a) * wide, 2 + Math.sin(a * 3 + phase) * 0.6, Math.sin(a) * wide), M.rotY(phase * 2 + i), M.rotZ(i));
      this.box(shard, [0, 0, 0], [0.13, 0.4, 0.13], TINT.hot, { glow: 1.8 });
    }
  }
}
