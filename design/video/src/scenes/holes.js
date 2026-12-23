import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { drawDiff, recordedEdit } from "../lib/diff.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { alpha, chips, type } from "../lib/versus.js";
import { BEAT } from "../timeline.js";

const beat = (n) => n * BEAT;
const IRIS = beat(3.6);
const PUNCH = beat(4);
const PUSH = beat(5);
const DROP = PUSH + 0.13;
const CLOSE = DROP + 0.95;
const RISE = CLOSE + 0.13;
const VERDICT = beat(8);
// When each of the six fall drawings gives way to the next. The sheep hangs in the air before it notices.
const FALL = [0.26, 0.44, 0.6, 0.74, 0.87, 1];
const TILE = 216;
const ASSETS = "/design/video/assets";
// Opus's own 34th move: sheep 2 goes into hole 1, which closes and leaves sheep 1.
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
  const after = run.steps[MOVE - 1].state;
  const [hx, hy, depth] = before.holes[0];
  const [, , left] = after.sheep[0];
  const push = out(ramp(t, PUSH, PUSH + 0.16));
  const frame = Math.floor(t * 7);
  const slide = (from, to) => [lerp(from[0], to[0], push), lerp(from[1], to[1], push)];
  const digit = (sheet, value) => cellOf(sheet, 2 * value - 1 + (frame % 2), 4);

  env.drawState(ctx, { ...before, players: [], sheep: [] }, env.sprites, { tile: TILE, frame });
  before.grid.forEach((row, y) => row.includes("P") && outlinePen(ctx, row.indexOf("P") * TILE, y * TILE, TILE));

  ctx.imageSmoothingEnabled = false;
  if (t >= PUNCH && t < CLOSE) {
    const open = Math.max(0, outBack(ramp(t, PUNCH, PUNCH + 0.16)));
    const falling = t >= DROP && art.fall;
    sprite(ctx, falling ? cellOf(art.fall, 0, 3) : [art.hole, 0, (frame % 2) * 128, 128, 128], hx, hy, open);
    if (t < DROP) sprite(ctx, digit(art.digits, depth), hx, hy, open);
  }
  if (t >= DROP && t < CLOSE) {
    const k = ramp(t, DROP, CLOSE);
    if (art.fall) sprite(ctx, cellOf(art.fall, 1 + FALL.findIndex((end) => k < end), 3), hx, hy);
    else sprite(ctx, cellOf(env.sprites.sheep, 0, 2), hx, hy, 1 - ramp(k, FALL[0], 1));
    if (k < FALL[0]) sprite(ctx, digit(env.sprites.digits, before.sheep[0][2]), hx, hy);
  }
  if (t >= CLOSE && t < RISE) {
    const k = ramp(t, CLOSE, RISE);
    if (art.close) sprite(ctx, cellOf(art.close, 2 + Math.min(2, Math.floor(k * 3)), 2), hx, hy);
    else sprite(ctx, [art.hole, 0, 0, 128, 128], hx, hy, 1 - k);
  }
  if (t >= RISE) {
    const pop = Math.max(0, outBack(ramp(t, RISE, RISE + 0.18)));
    sprite(ctx, cellOf(env.sprites.sheep, t < RISE + 0.18 ? 0 : frame % 3, 2), hx, hy, pop);
    sprite(ctx, digit(env.sprites.digits, left), hx, hy, pop);
  }
  const [sx, sy, value] = before.sheep[0];
  const sheep = t < DROP ? [[...slide([sx, sy], [hx, hy]), value]] : [];
  // An empty grid paints no ground, so this only adds the moving pieces.
  env.drawState(ctx, { ...before, grid: [""], sheep, players: [slide(before.players[0], after.players[0])] }, env.sprites, { tile: TILE, frame });
  chips(ctx, (hx + 0.5) * TILE, (hy + 0.5) * TILE, ramp(t, PUNCH, PUNCH + 0.45), { color: "#2c5f30", reach: 260 });
}

function board(ctx, t, env) {
  const iris = inOut(ramp(t, IRIS, PUNCH));
  if (iris <= 0) return;
  const [hx, hy] = run.steps[MOVE - 2].state.holes[0];
  const hole = [(hx - 4) * TILE + TILE / 2 + 960, (hy - 3.4) * TILE + TILE / 2 + 540];
  const near = inOut(ramp(t, PUSH, DROP + 0.45)) - inOut(ramp(t, CLOSE + 0.1, VERDICT));
  const zoom = 1 + 0.75 * near;
  ctx.save();
  if (iris < 1) {
    ctx.beginPath();
    ctx.arc(...hole, 1500 * iris, 0, Math.PI * 2);
    ctx.clip();
  }
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(0, 0, 1920, 1080);
  ctx.translate(lerp(hole[0], 960, near), lerp(hole[1], 560, near));
  ctx.scale(zoom, zoom);
  ctx.translate(-(hx + 0.5) * TILE, -(hy + 0.5) * TILE);
  level(ctx, t, env);
  ctx.restore();

  ctx.globalAlpha = iris;
  ctx.fillStyle = COLOR.ink;
  ctx.beginPath();
  ctx.roundRect(68, 32, 840, 138, 18);
  ctx.fill();
  ctx.globalAlpha = 1;

  const sum = ramp(t, RISE - 0.05, RISE + 0.12);
  if (sum > 0) {
    const from = run.steps[MOVE - 2].state;
    const text = `Sheep ${from.sheep[0][2]} − hole ${from.holes[0][2]} = sheep ${run.steps[MOVE - 1].state.sheep[0][2]}`;
    ctx.save();
    ctx.globalAlpha = sum;
    ctx.translate(hole[0], 850);
    ctx.scale(lerp(0.8, 1, outBack(sum)), lerp(0.8, 1, outBack(sum)));
    ctx.fillStyle = COLOR.ink;
    ctx.beginPath();
    ctx.roundRect(-520, -76, 1040, 152, 24);
    ctx.fill();
    type(ctx, text, 0, 28, 78, { align: "center", color: COLOR.gold });
    ctx.restore();
  }
}

function editor(ctx, t) {
  if (t >= PUNCH) return;
  ctx.fillStyle = "#12161f";
  ctx.beginPath();
  ctx.roundRect(96, 420, 1728, 464, 24);
  ctx.fill();
  // It waits until the title has passed on its way to the corner.
  type(ctx, "Holes subtract from sheep", 96, 330, 112, { color: alpha(COLOR.paper, ramp(t, 0.7, 0.78)) });
  type(ctx, "engine.py", 136, 490, 40, { font: FONT.mono, weight: 700, color: alpha(COLOR.paper, 0.75) });
  type(ctx, "Code written by Claude Opus 5.6", 1784, 490, 40, { align: "right", color: alpha(COLOR.paper, 0.75) });
  drawDiff(ctx, code, ramp(t, 0.3, 0.78), { x: 126, y: 530, size: 66, width: 1668 });
}

export default {
  id: "holes",
  hits: [[PUNCH, 0.7], [VERDICT, 0.35]],
  calm: [[beat(1), PUNCH], [DROP, CLOSE]],
  async load(env) {
    const optional = (name) => env.image(`${ASSETS}/${name}`).catch(() => null);
    const [recorded, lines, hole, fall, close] = await Promise.all([
      env.replay("add_hole_mechanic/opus"),
      recordedEdit(env.LEVEL, 3),
      env.image(`${env.LEVEL}/derived_tasks/add_hole_mechanic/task/workspace/art/hole.png`),
      optional("sheep_fall.local.png"),
      optional("hole_close.local.png"),
    ]);
    run = recorded;
    code = lines;
    art = { hole, fall, close, digits: whitened(env.sprites.digits) };
  },
  draw(ctx, t, env) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
    editor(ctx, t);
    board(ctx, t, env);
    stamp(ctx, t - VERDICT, { x: 500, y: 520, passed: true, note: "15 of 15 new features work" });
    chapter(ctx, t, 4, "Implement new game mechanic");
  },
};
