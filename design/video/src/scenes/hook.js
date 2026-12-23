import { blend, drawCarrot, drawSheep } from "../lib/actors.js";
import { clamp, inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { drawBug, slab } from "../lib/logo.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../timeline.js";

const TILE = 176;
const PEN = [4, 4];
const STEPS = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };
const PENNED_AT = [5, 6, 7].map((beat) => beat * BEAT);

/** Plays legal moves from the README's 23-move win. This is a demonstration, not a model's run. */
function demonstrate(start, moves) {
  const states = [start];
  for (const letter of moves) {
    const last = states.at(-1);
    const [dx, dy] = STEPS[letter];
    const player = [last.players[0][0] + dx, last.players[0][1] + dy];
    const sheep = last.sheep.map(([x, y, v]) => (x === player[0] && y === player[1] ? [x + dx, y + dy, v] : [x, y, v]));
    states.push({ ...last, players: [player], sheep: sheep.filter(([x, y]) => x !== PEN[0] || y !== PEN[1]) });
  }
  return states;
}

export default {
  id: "hook",
  hits: [[BAR, 0.8], ...PENNED_AT.map((time) => [time, 0.55])],

  async load(env) {
    const run = await env.replay("multi_agent_4p/opus");
    this.team = [run.initial_state, ...run.steps.map((step) => step.state)];
    this.demo = demonstrate({ ...run.initial_state, players: [[2, 5]] }, "URURRRULULDDLULLDRRURDD");
    // The step at which each sheep is in the pen.
    this.marks = [3, 2, 1].map((value) => this.demo.findIndex((s) => !s.sheep.some((one) => one[2] === value)));
    this.ground = document.createElement("canvas");
    this.ground.width = this.ground.height = 8 * TILE;
    const ctx = this.ground.getContext("2d");
    env.drawState(ctx, { ...run.initial_state, sheep: [], players: [] }, env.sprites, { tile: TILE });
    run.initial_state.grid.forEach((row, y) => [...row].forEach((cell, x) => {
      if (cell === "#" || (x + y) % 2) return;
      ctx.fillStyle = cell === "~" ? "rgba(255, 255, 255, 0.05)" : "rgba(255, 255, 255, 0.055)";
      ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
    }));
  },

  draw(ctx, t, env) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    if (t < BAR - 1e-6) this.announce(ctx, t, env);
    else this.teach(ctx, t, env);
    drawBug(ctx, { x: 96, y: 82, spin: t * 0.12 });
  },

  board(ctx, t, env, scene, { ring = 0, tags = false, next = 0 } = {}) {
    const frame = Math.floor(t * 9);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(this.ground, 0, 0);
    const centre = (at) => (at + 0.5) * TILE;
    const [px, py] = PEN.map(centre);
    ctx.save();
    ctx.lineWidth = 9;
    ctx.strokeStyle = COLOR.gold;
    ctx.globalAlpha = 0.75 + 0.25 * Math.cos((t / BEAT) * Math.PI * 2);
    const half = TILE / 2 - 4 + 8 * ring;
    ctx.strokeRect(px - half, py - half, half * 2, half * 2);
    ctx.restore();
    const actors = [
      ...scene.sheep.map((one) => ({ ...one, kind: "sheep" })),
      ...scene.players.map((one, player) => ({ ...one, kind: "carrot", player })),
    ].sort((a, b) => a.y - b.y);
    for (const one of actors) {
      const [x, y] = [centre(one.x), centre(one.y)];
      if (one.kind === "sheep") {
        const size = TILE * 1.12 * (1 - one.gone);
        const covered = scene.players.some((p) => Math.abs(p.x - one.x) < 0.8 && p.y < one.y && one.y - p.y < 1.6);
        if (one.value === next && !covered) this.point(ctx, t, x, y - size * 0.62);
        if (size > 24) drawSheep(ctx, env.sprites, x, y, size, { value: one.value, frame, tilt: one.moving ? 0.1 * Math.sin(one.x * 9) : 0 });
        continue;
      }
      const speed = Math.sin(Math.PI * one.k) * Math.hypot(one.dx, one.dy);
      for (let g = 3; g > 0 && speed > 0.05; g--)
        drawCarrot(ctx, env.sprites, x - one.dx * g * TILE * 0.16 * speed, y - one.dy * g * TILE * 0.16 * speed, TILE * 1.05, { player: one.player, frame, shadow: 0, alpha: 0.32 - g * 0.08 });
      drawCarrot(ctx, env.sprites, x, y, TILE * 1.05, { player: one.player, frame, flip: one.dx < 0, tilt: 0.16 * speed * Math.sign(one.dx), squash: 0.1 * speed });
    }
    if (!tags) return;
    for (const one of scene.players) {
      const player = scene.players.indexOf(one);
      const [x, y] = [centre(one.x), centre(one.y)];
      ctx.save();
      ctx.strokeStyle = COLOR.players[player];
      ctx.lineWidth = 7;
      const r = TILE * 0.52;
      for (const [sx, sy] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        ctx.beginPath();
        ctx.moveTo(x + sx * r, y + sy * r * 0.55);
        ctx.lineTo(x + sx * r, y + sy * r);
        ctx.lineTo(x + sx * r * 0.55, y + sy * r);
        ctx.stroke();
      }
      ctx.font = `32px "${FONT.display}"`;
      const label = `AGENT ${player + 1}`;
      const width = ctx.measureText(label).width + 24;
      ctx.fillStyle = COLOR.players[player];
      ctx.fillRect(x - width / 2, y - r - 46, width, 42);
      ctx.fillStyle = COLOR.ink;
      ctx.textAlign = "center";
      ctx.fillText(label, x, y - r - 13);
      ctx.restore();
    }
  },

  point(ctx, t, x, y) {
    const bob = 14 * Math.abs(Math.sin((t / BEAT) * Math.PI * 2));
    ctx.save();
    ctx.translate(x, y - bob);
    ctx.beginPath();
    ctx.moveTo(-34, -44);
    ctx.lineTo(34, -44);
    ctx.lineTo(0, 0);
    ctx.closePath();
    ctx.lineJoin = "round";
    ctx.lineWidth = 14;
    ctx.strokeStyle = COLOR.ink;
    ctx.stroke();
    ctx.fillStyle = COLOR.hot;
    ctx.fill();
    ctx.restore();
  },

  shade(ctx, reach) {
    const dark = ctx.createLinearGradient(0, 0, reach, 0);
    dark.addColorStop(0, "rgba(11, 13, 18, 0.97)");
    dark.addColorStop(0.55, "rgba(11, 13, 18, 0.86)");
    dark.addColorStop(1, "rgba(11, 13, 18, 0)");
    ctx.fillStyle = dark;
    ctx.fillRect(0, 0, reach, HEIGHT);
  },

  announce(ctx, t, env) {
    const scene = blend(this.team, 1.4 + (t / BAR) * 16.4, PEN);
    ctx.save();
    const zoom = lerp(1.2, 0.97, out(ramp(t, 0, 0.5))) + 0.06 * ramp(t, 0.5, BAR);
    ctx.translate(1450, 560);
    ctx.rotate(lerp(-0.12, -0.06, t / BAR));
    ctx.scale(zoom, zoom);
    ctx.translate(-4.1 * TILE, -3.6 * TILE);
    this.board(ctx, t, env, scene, { tags: true });
    ctx.restore();
    this.shade(ctx, 1240);
    const lines = [["AI AGENTS", 0, 400, COLOR.hot, "#7d1f04"], ["ARE PLAYING", 1, 610, COLOR.paper, "#4a4c58"], ["VIDEO GAMES", 2, 830, COLOR.paper, "#4a4c58"]];
    for (const [text, beat, y, fill, side] of lines) {
      const since = t - beat * BEAT;
      if (since < -1e-6) continue;
      const k = beat ? ramp(since, -0.01, 0.2) : 0.55 + 0.45 * ramp(since, 0, 0.12);
      ctx.save();
      const up = beat ? 1 : ramp(t, BEAT - 0.09, BEAT + 0.08);
      ctx.translate(96, y + 230 * (1 - inOut(up)));
      const size = beat ? lerp(1.7, 1, outBack(k)) : lerp(1.9, 1.6, outBack(k)) - 0.6 * outBack(up);
      ctx.globalAlpha = clamp(k * 5);
      ctx.scale(size, size);
      slab(ctx, text, 0, 0, 900, { fill, side, align: "left" });
      ctx.restore();
    }
  },

  /** Fractional step of the demonstration: the walk is fast, each push into the pen lands on a beat. */
  demoStep(t) {
    let [time, step] = [BAR, 0];
    for (let i = 0; i < 3; i++) {
      const [at, mark] = [PENNED_AT[i], this.marks[i]];
      const push = at - 0.13;
      if (t < push) return lerp(step, mark - 1, i ? ramp(t, time + 0.05, push) : inOut(ramp(t, BAR + 0.12, push)));
      if (t < at) return lerp(mark - 1, mark, ramp(t, push, at));
      [time, step] = [at, mark];
    }
    return lerp(step, this.demo.length - 1, ramp(t, time + 0.05, time + 0.3));
  },

  teach(ctx, t, env) {
    const local = t - BAR;
    const scene = blend(this.demo, this.demoStep(t), PEN);
    const done = PENNED_AT.filter((time) => t >= time - 1e-6).length;
    const since = done ? t - PENNED_AT[done - 1] : 1;
    const pop = Math.exp(-since / 0.09);
    ctx.save();
    const zoom = lerp(1.35, 1.06, out(ramp(local, 0, 0.45))) + 0.05 * pop;
    ctx.translate(1330, 560);
    ctx.scale(zoom, zoom);
    ctx.translate(-4 * TILE, -3.7 * TILE);
    for (const one of scene.sheep) one.gone = 0;
    this.board(ctx, t, env, scene, { ring: pop * 2, next: 3 - done });
    const [px, py] = PEN.map((at) => (at + 0.5) * TILE);
    if (done && since < 0.26)
      drawSheep(ctx, env.sprites, px, py, TILE * 1.12 * (1 + 0.25 * pop) * (1 - ramp(since, 0.14, 0.26) ** 2), { value: 4 - done, squash: 0.22 * pop, frame: Math.floor(t * 9) });
    if (done && since < 0.42) {
      const k = since / 0.42;
      ctx.lineWidth = 22 * (1 - k);
      ctx.strokeStyle = COLOR.win;
      ctx.beginPath();
      ctx.arc(px, py, TILE * (0.4 + 1.5 * out(k)), 0, Math.PI * 2);
      ctx.stroke();
      for (let i = 0; i < 22; i++) {
        const angle = noise(i + done * 40) * Math.PI * 2;
        const far = TILE * (0.4 + (0.8 + noise(i + 90)) * out(k));
        const side = 20 * (1 - k) * (0.6 + noise(i + 7));
        ctx.fillStyle = [COLOR.win, COLOR.gold, COLOR.paper][i % 3];
        ctx.fillRect(px + Math.cos(angle) * far - side / 2, py + Math.sin(angle) * far - side / 2, side, side);
      }
    }
    ctx.restore();
    this.shade(ctx, 1080);

    const lines = [["PUSH", 0, 300], ["SHEEP", 0.06, 480], ["INTO THE PEN", 0.12, 610]];
    lines.forEach(([text, delay, y], i) => {
      const k = ramp(local, delay, delay + 0.2);
      if (k <= 0) return;
      ctx.save();
      ctx.translate(96 - 500 * (1 - out(k)), y);
      slab(ctx, text, 0, 0, i === 0 ? 440 : i === 1 ? 560 : 660, { fill: i === 2 ? COLOR.gold : COLOR.paper, side: i === 2 ? "#6b4a00" : "#4a4c58", align: "left" });
      ctx.restore();
    });

    ctx.strokeStyle = COLOR.paper;
    ctx.lineWidth = 9;
    ctx.lineCap = ctx.lineJoin = "round";
    ctx.globalAlpha = ramp(local, 0.3, 0.45);
    for (const x of [309, 544]) {
      ctx.beginPath();
      ctx.moveTo(x - 7, 782);
      ctx.lineTo(x + 9, 800);
      ctx.lineTo(x - 7, 818);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
    [3, 2, 1].forEach((value, i) => {
      const k = outBack(ramp(local, 0.16 + i * 0.05, 0.4 + i * 0.05));
      if (k <= 0) return;
      const state = i < done ? "done" : i === done ? "next" : "later";
      const hit = i === done - 1 ? pop : 0;
      ctx.save();
      ctx.translate(96 + 95 + i * 235, 800);
      ctx.scale(k * (1 + 0.35 * hit), k * (1 + 0.35 * hit));
      ctx.fillStyle = state === "done" ? COLOR.win : state === "next" ? COLOR.hot : "#2a2e39";
      ctx.beginPath();
      ctx.roundRect(-95, -95, 190, 190, 34);
      ctx.fill();
      ctx.fillStyle = state === "later" ? "#8a8f9e" : COLOR.ink;
      ctx.font = `150px "${FONT.display}"`;
      ctx.textAlign = "center";
      ctx.fillText(String(value), 0, 54);
      ctx.restore();
    });
  },
};
