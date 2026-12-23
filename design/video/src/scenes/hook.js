import { blend, drawCarrot, drawCell, drawSheep } from "../lib/actors.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { drawLockup, headline } from "../lib/logo.js";
import { COLOR, FONT, fit } from "../lib/theme.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../timeline.js";

const TILE = 160;
const STAGE = { x: 700, y: -20, scale: 1 };
const SHELF = { x: 96, y: 204, scale: 0.525 };
const PEN = [4, 4];
const STEPS = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };
// When "Agents playtest your games" takes over from the opening line.
const CLAIM = 2 * BEAT;
const CARD = 2 * BAR;
const FOUR = CARD + BEAT / 2;
// The end of the four agents' winning run: the step it is on at each time. Sheep 3, 2 and 1 and then an agent reach the pen
// on steps 13, 14, 17 and 18, each on the beat or half beat.
const FINISH = [[0, 10.4], [BEAT, 13], [1.5 * BEAT, 14], [3 * BEAT, 17], [3.5 * BEAT, 18]];
const PENNED = FINISH.slice(1).map(([time]) => time);
// The hook opens close on the pen and pulls back.
const CLOSE = 1.5;
// When sheep 3, 2 and 1 and then the carrot reach the pen.
const LANDED = [4.75, 5.625, 6.5, 7.25].map((beat) => beat * BEAT);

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
  hits: [...PENNED.map((time, i) => [time, i ? 0.3 : 0.5]), ...LANDED.map((time) => [time, 0.3]), [FOUR, 0.6]],

  async load(env) {
    // The game's own title art. It is not in the repository, so without it the name is set in type.
    this.title = await env.image("/design/video/assets/title_logo.local.png").catch(() => null);
    const run = await env.replay("multi_agent_4p/opus");
    this.team = [run.initial_state, ...run.steps.map((step) => step.state)];
    this.demo = demonstrate({ ...run.initial_state, players: [[2, 5]] }, "URURRRULULDDLULLDRRURDD");
    this.marks = [3, 2, 1].map((value) => this.demo.findIndex((s) => !s.sheep.some((one) => one[2] === value)));
    this.marks.push(this.demo.length - 1);
    this.ground = document.createElement("canvas");
    this.ground.width = this.ground.height = 8 * TILE;
    const ctx = this.ground.getContext("2d");
    run.initial_state.grid.forEach((row, y) =>
      [...row].forEach((cell, x) => drawCell(ctx, env.sprites, cell, x * TILE, y * TILE, TILE, (x + y) % 2)));
  },

  draw(ctx, t, env) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    if (t < BAR - 1e-6) this.announce(ctx, t, env);
    else if (t < CARD - 1e-6) this.teach(ctx, t, env);
    else this.ask(ctx, t, env);
    drawLockup(ctx, 84, 96);
  },

  board(ctx, t, env, scene, { tags = 0, next = null, at = STAGE, front = () => {} } = {}) {
    ctx.save();
    ctx.translate(at.x, at.y);
    ctx.scale(at.scale, at.scale);
    this.play(ctx, t, env, scene, { tags, next });
    front();
    ctx.restore();
  },

  play(ctx, t, env, scene, { tags, next }) {
    const frame = Math.floor(t * 9);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(this.ground, 0, 0);
    const centre = (at) => (at + 0.5) * TILE;
    const actors = [...scene.sheep, ...scene.players.map((one, player) => ({ ...one, player }))].sort((a, b) => a.y - b.y);
    for (const one of actors) {
      const [x, y] = [centre(one.x), centre(one.y)];
      if (one.value) {
        const size = TILE * 1.12 * (1 - one.gone);
        if (one.gone < 0.8) drawSheep(ctx, env.sprites, x, y, size, { value: one.value, frame, tilt: one.moving ? 0.08 * Math.sin(one.x * 9) : 0 });
      } else {
        const speed = Math.sin(Math.PI * one.k) * Math.hypot(one.dx, one.dy);
        drawCarrot(ctx, env.sprites, x, y, TILE * 1.08, { player: one.player, frame, flip: one.dx < 0, tilt: 0.14 * speed * Math.sign(one.dx), squash: 0.08 * speed });
      }
      const covered = one.value && scene.players.some((p) => Math.abs(p.x - one.x) < 0.8 && p.y < one.y && one.y - p.y < 1.6);
      if (next !== null && (one.value ?? 0) === next && !covered) this.point(ctx, t, x, y - TILE * 0.66);
    }
    if (!tags) return;
    ctx.globalAlpha = tags;
    scene.players.forEach((one, player) => {
      ctx.font = `600 36px "${FONT.display}"`;
      ctx.textAlign = "center";
      ctx.lineJoin = "round";
      ctx.lineWidth = 10;
      ctx.strokeStyle = COLOR.ink;
      const at = [`Agent ${player + 1}`, centre(one.x), centre(one.y) - TILE * 0.5];
      ctx.strokeText(...at);
      ctx.fillStyle = COLOR.players[player];
      ctx.fillText(...at);
    });
  },

  point(ctx, t, x, y) {
    ctx.save();
    ctx.translate(x, y - 12 * Math.abs(Math.sin((t / BEAT) * Math.PI)));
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

  announce(ctx, t, env) {
    const next = Math.max(1, FINISH.findIndex(([time]) => t < time));
    const [[from, first], [to, last]] = t < FINISH.at(-1)[0] ? [FINISH[next - 1], FINISH[next]] : [FINISH.at(-1), [BAR, 18]];
    const step = lerp(first, last, ramp(t, from, to));
    const zoom = lerp(CLOSE, 1, inOut(ramp(t, 0.12, 0.85)));
    const pen = PEN.map((at) => (at + 0.5) * TILE);
    const at = { x: STAGE.x + pen[0] * (1 - zoom), y: STAGE.y + pen[1] * (1 - zoom), scale: zoom };
    const landed = PENNED.findLast((time) => t >= time - 1e-6);
    ctx.save();
    ctx.beginPath();
    ctx.rect(STAGE.x, 0, WIDTH - STAGE.x, HEIGHT);
    ctx.clip();
    this.board(ctx, t, env, blend(this.team, step), { tags: 1, at, front: () => landed !== undefined && this.ring(ctx, t - landed) });
    ctx.restore();
    const second = t >= CLAIM - 1e-6;
    const lines = second
      ? [["Agents", 400, COLOR.hot], ["playtest", 556], ["your games", 690]]
      : [["Open source", 372], ["playtest", 524], ["framework", 656], ["for all gamers", 772, COLOR.hot]];
    const k = second ? ramp(t, CLAIM - 0.02, CLAIM + 0.18) : 1;
    ctx.globalAlpha = Math.min(1, 0.3 + k * 2.5);
    for (const [text, y, fill] of lines) headline(ctx, text, 92, y + 26 * (1 - out(k)), fit(ctx, text, 572), { fill, align: "left" });
    ctx.globalAlpha = 1;
  },

  /** The green ring round the pen, `since` seconds after something reached it. */
  ring(ctx, since) {
    if (since >= 0.4) return;
    const k = since / 0.4;
    ctx.lineWidth = 16 * (1 - k);
    ctx.strokeStyle = COLOR.win;
    ctx.beginPath();
    ctx.arc(...PEN.map((at) => (at + 0.5) * TILE), TILE * (0.6 + 0.6 * out(k)), 0, Math.PI * 2);
    ctx.stroke();
  },

  /** Fractional step of the demonstration: the walk is fast, each arrival in the pen lands on its time. */
  demoStep(t) {
    let [time, step] = [BAR, 0];
    for (let i = 0; i < LANDED.length; i++) {
      const [at, mark] = [LANDED[i], this.marks[i]];
      const push = at - 0.13;
      if (t < push) return lerp(step, mark - 1, i ? ramp(t, time + 0.05, push) : inOut(ramp(t, BAR + 0.06, push)));
      if (t < at) return lerp(mark - 1, mark, ramp(t, push, at));
      [time, step] = [at, mark];
    }
    return step;
  },

  teach(ctx, t, env) {
    const local = t - BAR;
    const scene = blend(this.demo, this.demoStep(t));
    const done = LANDED.filter((time) => t >= time - 1e-6).length;
    const since = done ? t - LANDED[done - 1] : 1;
    const pop = Math.exp(-since / 0.09);
    for (const one of scene.sheep) one.gone = 0;
    const [px, py] = PEN.map((at) => (at + 0.5) * TILE);
    const front = () => {
      if (done && done < 4 && since < 0.26)
        drawSheep(ctx, env.sprites, px, py, TILE * 1.12 * (1 + 0.15 * pop) * (1 - ramp(since, 0.14, 0.26) ** 2), { value: 4 - done, squash: 0.2 * pop, frame: Math.floor(t * 9) });
      if (done) this.ring(ctx, since);
    };
    this.board(ctx, t, env, scene, { next: done < 4 ? 3 - done : null, front });

    ctx.save();
    ctx.globalAlpha = ramp(local, 0, 0.18);
    if (this.title) {
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(this.title, 65 * (Math.floor(t * 4) % 2), 0, 65, 52, 152, 178, 455, 364);
    } else headline(ctx, "Carrot Count Sheep", 96, 440, 60, { align: "left" });
    ctx.fillStyle = "#1b202b";
    ctx.strokeStyle = COLOR.paper;
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.roundRect(96, 572, 560, 220, 24);
    ctx.fill();
    ctx.stroke();
    headline(ctx, "Push sheep", 376, 666, 88);
    headline(ctx, "into the pen", 376, 758, 88);
    ctx.restore();

    const [side, pitch, row] = [116, 148, 890];
    ctx.save();
    ctx.globalAlpha = ramp(local, 0.1, 0.25);
    ["3", "2", "1", "carrot"].forEach((what, i) => {
      const hit = i === done - 1 ? pop : 0;
      ctx.save();
      ctx.translate(96 + side / 2 + i * pitch, row);
      ctx.scale(1 + 0.2 * hit, 1 + 0.2 * hit);
      ctx.fillStyle = i < done ? COLOR.win : i === done ? COLOR.hot : "#2a2e39";
      ctx.beginPath();
      ctx.roundRect(-side / 2, -side / 2, side, side, 28);
      ctx.fill();
      if (what === "carrot") drawCarrot(ctx, env.sprites, 0, 0, 118, { shadow: 0, frame: Math.floor(t * 9), alpha: i <= done ? 1 : 0.45 });
      else {
        ctx.fillStyle = i > done ? "#8a8f9e" : COLOR.ink;
        ctx.font = `600 88px "${FONT.display}"`;
        ctx.textAlign = "center";
        ctx.fillText(what, 0, 31);
      }
      ctx.restore();
      if (i === 3) return;
      const x = 96 + side + i * pitch + 16;
      ctx.strokeStyle = COLOR.paper;
      ctx.lineWidth = 8;
      ctx.lineCap = ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(x - 7, row - 16);
      ctx.lineTo(x + 7, row);
      ctx.lineTo(x - 7, row + 16);
      ctx.stroke();
    });
    ctx.restore();
  },

  /** The board steps back to its first position, then becomes four: one level, with four challenges set on it. */
  ask(ctx, t, env) {
    const start = blend(this.demo, 0);
    if (t < FOUR - 1e-6) this.board(ctx, t, env, start, { at: SHELF });
    else [0, 1, 2, 3].forEach((i) => this.challenge(ctx, t, env, start, i));
    const line = (text, at, y, size, fill) => {
      if (t < at - 1e-6) return;
      const k = ramp(t, at - 0.02, at + 0.18);
      ctx.save();
      ctx.globalAlpha = Math.min(1, 0.3 + k * 2.5);
      ctx.translate(850, y);
      const land = 0.8 + 0.2 * outBack(k);
      ctx.scale(land, land);
      headline(ctx, text, 0, 0, size, { fill, align: "left" });
      ctx.restore();
    };
    line("One level,", CARD, 400, 150);
    line("4 unique", FOUR, 640, fit(ctx, "4 unique", 940), COLOR.hot);
    line("challenges", FOUR + 0.05, 830, fit(ctx, "challenges", 960), COLOR.hot);
  },

  /** One of the four boards. They start as quarters of the big one's place and each gets its number in turn. */
  challenge(ctx, t, env, scene, i) {
    const [side, gap] = [8 * TILE * SHELF.scale, 20];
    const small = (side - gap) / 2;
    const at = { x: SHELF.x + (i % 2) * (small + gap), y: SHELF.y + Math.floor(i / 2) * (small + gap), scale: small / (8 * TILE) };
    this.board(ctx, t, env, scene, { at });
    const k = ramp(t, FOUR + i * 0.05, FOUR + i * 0.05 + 0.16);
    if (k <= 0) return;
    ctx.save();
    ctx.fillStyle = "rgba(11, 13, 18, 0.5)";
    ctx.fillRect(at.x, at.y, small, small);
    ctx.translate(at.x + small / 2, at.y + small / 2);
    ctx.scale(outBack(k), outBack(k));
    ctx.fillStyle = COLOR.hot;
    ctx.beginPath();
    ctx.roundRect(-88, -88, 176, 176, 40);
    ctx.fill();
    headline(ctx, String(i + 1), 0, 50, 140, { fill: COLOR.ink });
    ctx.restore();
  },
};
