"use strict";
// Small cubes with a short life: chips of broken blocks, sparks, embers, fireflies and petals.

const LIMIT = 1400;

class Particles {
  constructor(world, boxes, calm) {
    this.world = world; this.boxes = boxes; this.list = []; this.random = randomFrom(99); this.calm = calm;
    this.flames = 0; this.owed = 0;
  }

  clear() { this.list.length = 0; }

  add(p) {
    if (this.calm && !p.needed) return;
    if (this.list.length >= LIMIT) this.list.shift();
    this.list.push({ age: 0, spin: this.random() * 6, rate: (this.random() - 0.5) * 9, fall: 14, drag: 0.6, glow: 0, tint: [1, 1, 1], solid: true, ...p });
  }

  spread(size) { return (this.random() - 0.5) * size; }

  chips(cell, id, count, force = 1) {
    const look = this.world.looks[id];
    if (!look || !look.side || look.shape === "none") return;
    const layers = [look.top ?? look.side, look.side].map(layerOf);
    for (let i = 0; i < count; i++) {
      this.add({
        pos: [cell[0] + 0.5 + this.spread(0.8), cell[1] + 0.5 + this.spread(0.8), cell[2] + 0.5 + this.spread(0.8)],
        vel: [this.spread(4.5) * force, (1 + this.random() * 3.6) * force, this.spread(4.5) * force],
        size: look.leafy ? 0.1 : 0.07 + this.random() * 0.1, life: 0.6 + this.random() * 0.7, layer: layers[i % 2],
        cut: 0.2, shift: Math.floor(this.random() * 12) / 16, fall: look.leafy ? 4 : 15, drag: look.leafy ? 2.4 : 0.6,
      });
    }
  }

  sparks(pos, count, tint, glow = 3, speed = 5) {
    for (let i = 0; i < count; i++) {
      const a = this.random() * 6.28, up = this.random();
      this.add({ pos: pos.slice(), vel: [Math.cos(a) * speed * this.random(), up * speed, Math.sin(a) * speed * this.random()],
        size: 0.05 + this.random() * 0.07, life: 0.4 + this.random() * 0.6, tint, glow, fall: 7, solid: false });
    }
  }

  petals(centre, spread, count) {
    for (let i = 0; i < count; i++) {
      this.add({ pos: [centre[0] + this.spread(spread), centre[1] + this.spread(8), centre[2] + this.spread(spread)],
        vel: [this.spread(1.5), -0.4, this.spread(1.5)], size: 0.11 + this.random() * 0.07, flat: true, life: 5 + this.random() * 5,
        tint: this.random() < 0.3 ? [1, 0.93, 0.95] : [1, 0.62, 0.77], glow: 0.22, fall: 0.55, drag: 0.7, flutter: 1.6 });
    }
  }

  // Things that are always in the air, tied to the place and the hour rather than to events.
  ambience(dt, { focus, night, sky, wave, heart, blossoms }) {
    this.owed += dt * 60;
    while (this.owed >= 1) {
      this.owed--;
      for (const [x, y, z] of this.world.torches) {
        if (this.random() < 0.13 && Math.hypot(x - focus[0], y - focus[1], z - focus[2]) < 34) {
          this.add({ pos: [x + 0.5 + this.spread(0.08), y + 0.72, z + 0.5 + this.spread(0.08)], vel: [this.spread(0.25), 0.7 + this.random() * 0.6, this.spread(0.25)],
            size: 0.11, shrink: true, life: 0.45 + this.random() * 0.35, tint: this.random() < 0.5 ? [1, 0.78, 0.3] : [1, 0.5, 0.16], glow: 5, fall: -0.6, solid: false });
        }
      }
      if (night > 0.35 && sky > 0.4 && this.random() < 0.3) {
        this.add({ pos: [focus[0] + this.spread(34), focus[1] + this.random() * 4 - 0.5, focus[2] + this.spread(34)], vel: [this.spread(0.8), 0.15, this.spread(0.8)],
          size: 0.07, life: 3 + this.random() * 3, tint: [0.8, 1, 0.45], glow: 4, fall: 0, drag: 0, blink: true, solid: false, flutter: 0.8 });
      }
      if (sky < 0.15 && this.random() < 0.3) {
        this.add({ pos: [focus[0] + this.spread(18), focus[1] + this.random() * 5, focus[2] + this.spread(18)], vel: [this.spread(0.3), 0.2, this.spread(0.3)],
          size: 0.045, life: 3 + this.random() * 3, tint: [0.45, 0.95, 0.95], glow: 1.4, fall: -0.02, drag: 0, blink: true, solid: false, flutter: 0.4 });
      }
      if (wave >= 0 && this.random() < 0.85) this.petals([heart[0], heart[1] + 14, heart[2]], blossoms ? 26 : 8, blossoms ? 2 : 1);
    }
  }

  step(dt, time) {
    const { world } = this;
    this.list = this.list.filter((p) => {
      p.age += dt;
      if (p.age > p.life) return false;
      const slow = Math.exp(-p.drag * dt);
      p.vel[1] -= p.fall * dt;
      if (p.flutter) { p.vel[0] += Math.sin(time * 2 + p.spin * 3) * p.flutter * dt; p.vel[2] += Math.cos(time * 1.7 + p.spin * 5) * p.flutter * dt; }
      for (let k = 0; k < 3; k++) {
        p.vel[k] *= slow;
        const before = p.pos[k];
        p.pos[k] += p.vel[k] * dt;
        if (p.solid && world.solid(p.pos[0], p.pos[1], p.pos[2])) { p.pos[k] = before; p.vel[k] *= k === 1 ? -0.25 : -0.4; if (k === 1) { p.vel[0] *= 0.6; p.vel[2] *= 0.6; p.rate *= 0.5; } }
      }
      p.spin += p.rate * dt;
      return true;
    });
  }

  draw(time) {
    const plain = layerOf("plain");
    for (const p of this.list) {
      const left = 1 - p.age / p.life, blink = p.blink ? 0.35 + 0.65 * Math.max(0, Math.sin(time * 2.4 + p.life * 9)) : 1;
      const size = p.size * (p.shrink ? left : Math.min(1, left * 5)) * (p.blink ? blink : 1);
      const turn = M.chain(M.move(...p.pos), M.rotY(p.spin), M.rotX(p.spin * 0.7), M.scale(size, p.flat ? size * 0.25 : size, size));
      this.boxes.add(turn, p.layer ?? plain, p.layer ?? plain, p.tint, p.glow * blink, p.cut ?? 1, p.shift ?? 0);
    }
  }
}
