import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { drawDiff, recordedEdit } from "../lib/diff.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { alpha, chips, type } from "../lib/versus.js";
import { BEAT } from "../timeline.js";

const beat = (n) => n * BEAT;
const CODE = [0.72, 1.2];
const PUNCH = beat(4);
const PUSH = beat(5);
const DROP = PUSH + 0.13;
const CLOSE = DROP + 0.95;
const RISE = CLOSE + 0.13;
const VERDICT = beat(8);
// When each of the six fall drawings gives way to the next. The sheep hangs in the air before it notices.
const FALL = [0.26, 0.44, 0.6, 0.74, 0.87, 1];
const TILE = 216;
// The board stands beside the code, and fills the screen for the fall.
const PANEL = { x: 1050, y: 200, width: 774, height: 800 };
const CARD = { x: 96, y: 330, width: 896, height: 292 };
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

/** How far the board has grown from its place beside the code to the full screen. */
const grown = (t) => inOut(ramp(t, PUSH - 0.04, DROP + 0.3)) - inOut(ramp(t, RISE - 0.06, VERDICT));

function board(ctx, t, env) {
  const [hx, hy] = run.steps[MOVE - 2].state.holes[0];
  const k = grown(t);
  const [x, y, width, height] = [lerp(PANEL.x, 0, k), lerp(PANEL.y, 0, k), lerp(PANEL.width, 1920, k), lerp(PANEL.height, 1080, k)];
  const zoom = lerp(0.83, 1.75, k);
  ctx.fillStyle = COLOR.paper;
  ctx.fillRect(x - 6, y - 6, width + 12, height + 12);
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, width, height);
  ctx.clip();
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(x, y, width, height);
  ctx.translate(x + width / 2, y + height / 2);
  ctx.scale(zoom, zoom);
  // Beside the code the pen is in frame. Up close the hole is in the middle.
  ctx.translate(-(hx + lerp(1.76, 0.5, k)) * TILE, -(hy + lerp(-0.1, 0.5, k)) * TILE);
  level(ctx, t, env);
  ctx.restore();

  ctx.save();
  ctx.globalAlpha = ramp(k, 0.5, 0.9);
  ctx.fillStyle = COLOR.ink;
  ctx.beginPath();
  ctx.roundRect(68, 32, 840, 138, 18);
  ctx.fill();
  ctx.restore();
}

/** The sum is written as it happens: over the fall, then under the code. */
function sum(ctx, t) {
  const first = ramp(t, DROP + 0.2, DROP + 0.38);
  if (first <= 0) return;
  const { sheep, holes } = run.steps[MOVE - 2].state;
  const start = `Sheep ${sheep[0][2]} − hole ${holes[0][2]} `;
  const end = `= sheep ${run.steps[MOVE - 1].state.sheep[0][2]}`;
  const k = grown(t);
  const size = lerp(66, 84, k);
  ctx.save();
  ctx.font = `600 ${size}px "${FONT.display}"`;
  const lead = ctx.measureText(start).width;
  const width = lead + ctx.measureText(end).width;
  const x = lerp(CARD.x, 960 - width / 2, k);
  const y = lerp(728, 960, k);
  const second = ramp(t, RISE - 0.05, RISE + 0.1);
  ctx.globalAlpha = first;
  ctx.fillStyle = alpha(COLOR.ink, 0.94);
  ctx.beginPath();
  ctx.roundRect(x - 44, y - size * 1.12, lerp(lead - size * 0.25, width, out(second)) + 88, size * 1.62, 24);
  if (k > 0) ctx.fill();
  type(ctx, start, x, y, size, { color: COLOR.gold });
  ctx.globalAlpha = second;
  type(ctx, end, x + lead, y, size, { color: COLOR.gold });
  ctx.restore();
}

function editor(ctx, t) {
  const { x, y, width, height } = CARD;
  ctx.fillStyle = "#12161f";
  ctx.beginPath();
  ctx.roundRect(x, y, width, height, 24);
  ctx.fill();
  // It waits until the title has passed on its way to the corner.
  type(ctx, "Holes subtract from sheep", x, 284, 69, { color: alpha(COLOR.paper, ramp(t, 0.7, 0.78)) });
  type(ctx, "engine.py", x + 34, y + 58, 36, { font: FONT.mono, weight: 700, color: alpha(COLOR.paper, 0.75) });
  type(ctx, "Code written by Claude Opus 5.6", x + width - 34, y + 58, 36, { align: "right", color: alpha(COLOR.paper, 0.75) });
  drawDiff(ctx, code, ramp(t, ...CODE), { x, y: y + 88, size: 38, width, lit: ramp(t, RISE, VERDICT) });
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
    sum(ctx, t);
    stamp(ctx, t - VERDICT, { x: 352, y: 892, passed: true, note: "15 of 15 features work", scale: 0.88 });
    // What the features are, from the names of the recorded checks.
    ["Rules", "Drawing", "Undo", "New level"].forEach((name, i) => {
      const k = ramp(t, VERDICT + 0.1 + i * 0.05, VERDICT + 0.25 + i * 0.05);
      type(ctx, name, 760, 806 + i * 58, 42, { color: alpha(COLOR.paper, k) });
      type(ctx, "✓", 706, 806 + i * 58, 42, { color: alpha(COLOR.win, k) });
    });
    chapter(ctx, t, 4, "Implement new game mechanic");
  },
};
