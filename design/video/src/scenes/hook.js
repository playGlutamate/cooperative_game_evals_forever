import { blend, drawCarrot, drawCell, drawSheep } from "../lib/actors.js";
import { inOut, lerp, out, ramp } from "../lib/ease.js";
import { slab } from "../lib/logo.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../timeline.js";

const TILE = 160;
const STAGE = { x: 700, y: -20, scale: 1 };
const SHELF = { x: 96, y: 204, scale: 0.525 };
const COLUMN = 560;
const TESTED = 2 * BEAT;
const PEN = [4, 4];
const STEPS = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };
const CARD = 2 * BAR;
const FOUR = CARD + BEAT / 2;
// When sheep 3, 2 and 1 and then the carrot reach the pen.
const LANDED = [4.75, 5.625, 6.5, 7.25].map((beat) => beat * BEAT);
const GREY = "#4a4c58";
const EMBER = "#7d1f04";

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
  hits: LANDED.map((time) => [time, 0.3]),

  async load(env) {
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
      ctx.font = `34px "${FONT.display}"`;
      ctx.textAlign = "center";
      ctx.lineJoin = "round";
      ctx.lineWidth = 10;
      ctx.strokeStyle = COLOR.ink;
      const at = [`AGENT ${player + 1}`, centre(one.x), centre(one.y) - TILE * 0.5];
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

  /** Lines of type down the left, as wide as the column unless `most` caps their size. */
  column(ctx, lines, top) {
    let y = top;
    for (const [text, fill, side, most = 210] of lines) {
      ctx.font = `100px "${FONT.display}"`;
      const size = Math.min(most, (100 * COLUMN) / ctx.measureText(text).width);
      const width = (ctx.measureText(text).width * size) / 100;
      y += size * 0.72;
      slab(ctx, text, 96, y, width, { fill, side, align: "left" });
      y += 46 + size * 0.07;
    }
  },

  announce(ctx, t, env) {
    this.board(ctx, t, env, blend(this.team, 1.4 + (t / BAR) * 16.4), { tags: ramp(t, TESTED - 0.02, TESTED + 0.1) });
    if (t < TESTED - 1e-6)
      this.column(ctx, [["OPEN", COLOR.paper, GREY], ["SOURCE.", COLOR.paper, GREY], ["FOR ALL", COLOR.hot, EMBER], ["GAMERS.", COLOR.hot, EMBER]], 240);
    else this.column(ctx, [["AGENTS", COLOR.paper, GREY, 88], ["PLAYTEST", COLOR.hot, EMBER], ["YOUR", COLOR.paper, GREY, 88], ["GAMES.", COLOR.paper, GREY, 88]], 325);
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
      if (done && since < 0.4) {
        const k = since / 0.4;
        ctx.lineWidth = 16 * (1 - k);
        ctx.strokeStyle = COLOR.win;
        ctx.beginPath();
        ctx.arc(px, py, TILE * (0.6 + 0.6 * out(k)), 0, Math.PI * 2);
        ctx.stroke();
      }
    };
    this.board(ctx, t, env, scene, { next: done < 4 ? 3 - done : null, front });

    this.column(ctx, [["PUSH", COLOR.paper, GREY], ["SHEEP", COLOR.paper, GREY], ["INTO THE PEN", COLOR.gold, "#6b4a00"]], 215);

    const [side, pitch, row] = [116, 148, 815];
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
        ctx.font = `94px "${FONT.display}"`;
        ctx.textAlign = "center";
        ctx.fillText(what, 0, 34);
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

  /** The board steps back to its first position: the one level that all four challenges share. */
  ask(ctx, t, env) {
    this.board(ctx, t, env, blend(this.demo, 0), { at: SHELF });
    slab(ctx, "ONE LEVEL.", 850, 400, 974, { side: GREY, align: "left" });
    const k = out(ramp(t, FOUR - 0.02, FOUR + 0.12));
    if (k <= 0) return;
    ctx.globalAlpha = k;
    slab(ctx, "4 UNIQUE", 850, 620 + 30 * (1 - k), 974, { fill: COLOR.hot, side: EMBER, align: "left" });
    slab(ctx, "CHALLENGES.", 850, 790 + 30 * (1 - k), 974, { fill: COLOR.hot, side: EMBER, align: "left" });
  },
};
