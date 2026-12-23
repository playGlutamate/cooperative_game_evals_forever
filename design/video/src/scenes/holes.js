import { drawDiff, recordedEdit } from "../lib/diff.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { alpha, backdrop, burst, challengeTitle, shake, type } from "../lib/versus.js";
import { BEAT } from "../timeline.js";

const beat = (n) => n * BEAT;
const IRIS = beat(3.5);
const PUNCH = beat(4);
const PUSH = beat(4.3);
const DROP = PUSH + 0.13;
const FALL = 0.42;
const CLOSE = DROP + FALL;
const RISE = CLOSE + 0.13;
const WALK = beat(6.5);
const VERDICT = beat(6);
const TILE = 240;
const ASSETS = "/design/video/assets";
// Opus's own 34th move: sheep 2 goes into hole 1, which closes and leaves sheep 1. Move 35 walks over the spot.
const MOVE = 34;

let run;
let code;
let art;

const cellOf = (sheet, index, columns) => [sheet, (index % columns) * 128, Math.floor(index / columns) * 128, 128, 128];

function whitened(picture) {
  const canvas = document.createElement("canvas");
  canvas.width = picture.width;
  canvas.height = picture.height;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(picture, 0, 0);
  ctx.globalCompositeOperation = "source-in";
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  return canvas;
}

function sprite(ctx, cell, x, y, scale = 1) {
  const size = TILE * scale;
  ctx.drawImage(...cell, (x + 0.5) * TILE - size / 2, (y + 0.5) * TILE - size / 2, size, size);
}

function level(ctx, t, env) {
  const before = run.steps[MOVE - 2].state;
  const middle = run.steps[MOVE - 1].state;
  const after = run.steps[MOVE].state;
  const [hx, hy, depth] = before.holes[0];
  const push = out(ramp(t, PUSH, PUSH + 0.16));
  const walk = out(ramp(t, WALK, WALK + 0.2));
  const frame = Math.floor(t * 7);
  const mix = (a, b, k) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k)];

  const carrot = walk > 0 ? mix(middle.players[0], after.players[0], walk) : mix(before.players[0], middle.players[0], push);
  const sheep = [];
  if (t < DROP) {
    const [x, y, value] = before.sheep[0];
    sheep.push([...mix([x, y], [hx, hy], push), value]);
  } else if (t >= RISE + 0.16) {
    sheep.push([...mix(middle.sheep[0], after.sheep[0], walk), middle.sheep[0][2]]);
  }
  env.drawState(ctx, { ...before, players: [], sheep: [] }, env.sprites, { tile: TILE, frame });

  ctx.imageSmoothingEnabled = false;
  const open = outBack(ramp(t, PUNCH, PUNCH + 0.18));
  const digit = (value) => {
    const index = 2 * value - 1 + (frame % 2);
    return [index, 4];
  };
  if (t >= PUNCH && t < CLOSE) {
    const falling = t >= DROP && art.fall;
    sprite(ctx, falling ? cellOf(art.fall, 0, 3) : [art.hole, 0, (frame % 2) * 128, 128, 128], hx, hy, open);
    if (t < DROP) sprite(ctx, cellOf(art.digits, ...digit(depth)), hx, hy, open);
  }
  if (t >= DROP && t < CLOSE) {
    const k = ramp(t, DROP, CLOSE);
    if (art.fall) sprite(ctx, cellOf(art.fall, 1 + Math.min(5, Math.floor(k * 6)), 3), hx, hy);
    else sprite(ctx, cellOf(env.sprites.sheep, 0, 2), hx, hy, 1 - k);
  }
  if (t >= CLOSE && t < RISE) {
    const k = ramp(t, CLOSE, RISE);
    if (art.close) sprite(ctx, cellOf(art.close, 2 + Math.min(2, Math.floor(k * 3)), 2), hx, hy);
    else sprite(ctx, [art.hole, 0, 0, 128, 128], hx, hy, 1 - k);
  }
  if (t >= RISE && t < RISE + 0.16) {
    const pop = outBack(ramp(t, RISE, RISE + 0.16));
    sprite(ctx, cellOf(env.sprites.sheep, 0, 2), hx, hy, pop);
    sprite(ctx, cellOf(env.sprites.digits, ...digit(middle.sheep[0][2])), hx, hy, pop);
  }
  // An empty grid paints no ground, so this only adds the moving pieces.
  env.drawState(ctx, { ...before, grid: [""], sheep, players: [carrot] }, env.sprites, { tile: TILE, frame });

  const at = [(hx + 0.5) * TILE, (hy + 0.5) * TILE];
  burst(ctx, ...at, ramp(t, PUNCH, PUNCH + 0.55), { color: COLOR.hot, reach: 420, count: 40, size: 26, seed: 3 });
  burst(ctx, ...at, ramp(t, CLOSE, CLOSE + 0.5), { color: COLOR.win, reach: 300, count: 28, size: 20, seed: 9 });
}

function board(ctx, t, env) {
  const iris = ramp(t, IRIS, PUNCH);
  if (iris <= 0) return;
  ctx.save();
  if (iris < 1) {
    ctx.beginPath();
    ctx.arc(960, 540, 1150 * inOut(iris), 0, Math.PI * 2);
    ctx.clip();
  }
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(-60, -60, 2040, 1200);
  const closer = 0.12 * (inOut(ramp(t, PUSH, DROP + 0.3)) - inOut(ramp(t, CLOSE, VERDICT + 0.2)));
  const zoom = lerp(1.35, 1, inOut(ramp(t, IRIS, PUNCH))) + closer + 0.06 * ramp(t, VERDICT, beat(8));
  ctx.translate(960, 540);
  ctx.scale(zoom, zoom);
  ctx.translate(-4 * TILE, -3.5 * TILE);
  level(ctx, t, env);
  ctx.restore();

  if (iris < 1) {
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 16;
    ctx.beginPath();
    ctx.arc(960, 540, 1150 * inOut(iris), 0, Math.PI * 2);
    ctx.stroke();
  }
  const top = ctx.createLinearGradient(0, 0, 0, 260);
  top.addColorStop(0, alpha(COLOR.ink, 0.95));
  top.addColorStop(0.65, alpha(COLOR.ink, 0.8));
  top.addColorStop(1, alpha(COLOR.ink, 0));
  ctx.globalAlpha = iris;
  ctx.fillStyle = top;
  ctx.fillRect(-60, -60, 2040, 320);
  ctx.globalAlpha = 1;
}

function editor(ctx, t) {
  if (t >= PUNCH) return;
  const lit = inOut(ramp(t, 0.72, 1));
  ctx.save();
  ctx.translate(960, 600);
  const zoom = lerp(1.12, 1, lit) + 0.04 * ramp(t, 1, PUNCH);
  ctx.scale(zoom, zoom);
  ctx.translate(-960, -600);
  ctx.globalAlpha = lerp(0.32, 1, lit) * ramp(t, 0, 0.15);
  ctx.fillStyle = "#12161f";
  ctx.strokeStyle = alpha(COLOR.win, 0.7);
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.roundRect(96, 336, 1728, 648, 24);
  ctx.fill();
  ctx.stroke();
  type(ctx, "engine.py", 136, 392, 36, { font: FONT.mono, weight: 700, color: alpha(COLOR.paper, 0.75) });
  type(ctx, "the code Claude Opus 5.6 wrote", 1784, 392, 36, { font: FONT.body, weight: 700, align: "right", color: COLOR.win });
  drawDiff(ctx, code, ramp(t, 0.1, beat(3.1)), { x: 126, y: 420, size: 45, width: 1668 });
  ctx.restore();

  const say = ramp(t, 0.86, 1.04);
  if (say > 0) {
    ctx.save();
    ctx.globalAlpha = say;
    type(ctx, "AI WRITES A NEW RULE", 96, 284, 88 * lerp(1.3, 1, outBack(say)), { color: COLOR.win, glow: alpha(COLOR.win, 0.6) });
    ctx.restore();
  }
}

export default {
  id: "holes",
  async load(env) {
    const optional = (name) => env.image(`${ASSETS}/${name}`).catch(() => null);
    let hole;
    [run, code, hole, ...art] = await Promise.all([
      env.replay("add_hole_mechanic/opus"),
      recordedEdit(env.LEVEL),
      env.image(`${env.LEVEL}/derived_tasks/add_hole_mechanic/task/workspace/art/hole.png`),
      optional("sheep_fall.local.png"),
      optional("hole_close.local.png"),
    ]);
    art = { hole, fall: art[0], close: art[1], digits: whitened(env.sprites.digits) };
  },
  draw(ctx, t, env) {
    backdrop(ctx, t, COLOR.win, 0.1);
    ctx.save();
    ctx.translate(...shake(t, [[0.18, 16], [PUNCH, 34], [CLOSE, 14], [VERDICT, 22]]));
    editor(ctx, t);
    board(ctx, t, env);
    challengeTitle(ctx, t, "4", "CHANGE THE GAME");

    const holes = ramp(t, PUNCH + 0.02, PUNCH + 0.2);
    if (holes > 0 && t < VERDICT) {
      type(ctx, "NOW IT HAS HOLES", 960, 960, 110 * lerp(1.7, 1, outBack(holes)), { align: "center", stroke: 26, color: COLOR.gold });
    }
    const verdict = ramp(t, VERDICT, VERDICT + 0.22);
    if (verdict > 0) {
      ctx.globalAlpha = verdict;
      ctx.fillStyle = alpha(COLOR.ink, 0.92);
      ctx.fillRect(-60, 790, 2040, 236);
      ctx.fillStyle = COLOR.win;
      ctx.fillRect(-60, 790, 2040, 8);
      ctx.fillRect(-60, 1018, 2040, 8);
      const size = lerp(2, 1, outBack(verdict));
      ctx.translate(960, 910);
      ctx.scale(size, size);
      type(ctx, "15/15", -864, 62, 176, { color: COLOR.win, glow: COLOR.win });
      type(ctx, "FEATURES WORK", 864, 42, 116, { align: "right" });
    }
    ctx.restore();

    for (const [at, power] of [[0.12, 0.5], [PUNCH, 0.75], [VERDICT, 0.4]]) {
      const k = 1 - ramp(t, at, at + 0.2);
      if (t >= at && k > 0) {
        ctx.fillStyle = `rgba(255,255,255,${power * k * k})`;
        ctx.fillRect(0, 0, 1920, 1080);
      }
    }
  },
};
