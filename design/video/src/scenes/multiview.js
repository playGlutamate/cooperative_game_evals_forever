import { VIEWS, createBoard3d, inPicture } from "../lib/board3d.js";
import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { arrive, backdrop, caption, player } from "../lib/cursor.js";
import { inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BEAT } from "../timeline.js";

const FOLD = [0.6, 1.4];
const POP = (i) => 1.2 + i * 0.02;
const FLASH = (i) => BEAT * 3 + i * 0.075;
const GIVEN = 1.2;
const BLACKOUT = 2.46;
const SEND = (i) => BLACKOUT + 0.08 + i * 0.035;
const FLIGHT = 0.16;
const RIGHT = 3.2;
const RUN = [RIGHT + 0.05, 3.72];
const PASSED = BEAT * 8;
const TILE = 96;
// The flat board: pixels a tile, and how far below the middle of the frame it sits, clear of the title.
const FLAT = 90;
const LOW = 0;
const PEN = [4, 4];
// The map is built in the middle, then moves left to make room for the verdict. x, y, tile size.
const BUILD = [960 - 4 * 84, 190, 84];
const VERDICT = [110, 190, 84];
// It fills the height once the caption has gone.
const LARGE = 97;

// Where each photo lands: centre x, centre y, tilt. Both piles keep clear of the map and the captions.
const SLOTS = [
  [205, 285, -0.05], [1715, 285, 0.05], [395, 375, 0.04], [1525, 375, -0.04], [205, 490, 0.04],
  [1715, 490, -0.05], [395, 585, -0.05], [1525, 585, 0.05], [205, 705, -0.03], [1715, 705, 0.04],
];
const PHOTO = 350;
// Nothing in flight rises above this, so the title and the model's name stay clear.
const CEILING = 152;

let start;
let run;
let photos;
let scene;
let board;
let finder;

export default {
  id: "multiview",
  hits: [[PASSED, 0.4]],
  async load(env) {
    run = await env.replay("multi_view/opus");
    start = run.initial_state;
    const folder = `${env.LEVEL}/derived_tasks/multi_view/task/workspace/images`;
    const pictures = await Promise.all(VIEWS.map((_, i) => env.image(`${folder}/view_${String(i + 1).padStart(2, "0")}.png`)));
    // Canvas copies, because Chrome reuses whichever scaled copy of an <img> it made first, which depends on frame order.
    photos = pictures.map((picture) => {
      const copy = document.createElement("canvas");
      copy.width = PHOTO * 2;
      copy.height = Math.round((PHOTO * 4) / 3);
      const pen = copy.getContext("2d");
      pen.imageSmoothingQuality = "high";
      pen.drawImage(picture, 0, 0, copy.width, copy.height);
      return copy;
    });
    scene = createBoard3d(start, env.sprites);
    board = document.createElement("canvas");
    board.width = board.height = 8 * TILE;
    env.drawState(board.getContext("2d"), start, env.sprites, { tile: TILE });
    // Each tile is handed to one of the photos that has it in frame, sharing them out evenly.
    const load = VIEWS.map(() => 0);
    finder = Array.from({ length: 64 }, (_, i) => {
      const seen = VIEWS.map((_, v) => v).filter((v) => inPicture(v, i % 8, Math.floor(i / 8)));
      const best = (seen.length ? seen : load.map((_, v) => v)).reduce((a, b) => (load[b] < load[a] ? b : a));
      load[best]++;
      return best;
    });
  },

  draw(ctx, t, env) {
    backdrop(ctx, 960, 540);
    if (t < BLACKOUT + 0.15) board3d(ctx, t, env);
    piles(ctx, t);
    if (t >= BLACKOUT) {
      ctx.save();
      ctx.globalAlpha = ramp(t, BLACKOUT, BLACKOUT + 0.1);
      map(ctx, t, env);
      ctx.restore();
    }
    if (t >= GIVEN) {
      const given = t < BLACKOUT;
      ctx.save();
      ctx.globalAlpha = 1 - ramp(t, PASSED, PASSED + 0.15);
      arrive(ctx, t, given ? GIVEN : BLACKOUT);
      if (given) caption(ctx, [["Agent only gets ", COLOR.paper], ["10 photos", COLOR.gold]], 960, 975, 104, { align: "center" });
      else caption(ctx, [["It must ", COLOR.paper], ["rebuild the map", COLOR.gold], [" and find the solution", COLOR.paper]], 960, 975, 76, { align: "center" });
      ctx.restore();
    }
    if (t >= PASSED) {
      stamp(ctx, t - PASSED, { x: 1400, y: 480, passed: true, note: "Map 100% correct", scale: 1.25 });
      ctx.save();
      arrive(ctx, t, PASSED + 0.06);
      caption(ctx, [["Solved in 23 moves, one attempt", COLOR.paper]], 1400, 760, 52, { align: "center" });
      ctx.restore();
    }
    chapter(ctx, t, 2, "3D reconstruction");
    if (t > 0.75) player(ctx, "Claude Opus 5.6");
  },
};

function board3d(ctx, t, env) {
  const fold = ramp(t, ...FOLD);
  const tip = inOut(ramp(t, FOLD[0], FOLD[1] + 0.08));
  const away = inOut(ramp(t, 1.24, 1.74));
  const leave = ramp(t, BLACKOUT, BLACKOUT + 0.15);
  ctx.save();
  // The title's verb rises through here until 0.7 s.
  ctx.globalAlpha = ramp(t, 0.69, 0.8) * (1 - leave);
  if (t < FOLD[0]) {
    ctx.translate(960 - 4 * FLAT, 540 + LOW - 4 * FLAT);
    env.drawState(ctx, start, env.sprites, { tile: FLAT });
    outlinePen(ctx, PEN[0] * FLAT, PEN[1] * FLAT, FLAT);
    ctx.restore();
    return;
  }
  // Straight down at FLAT px a tile is where drawState leaves off.
  const flatDistance = 1080 / FLAT / 2 / Math.tan((35 * Math.PI) / 360);
  const view = {
    pitch: lerp(lerp(90, 33, tip), 44, away) + 40 * leave,
    turn: lerp(0, -38, tip) + ramp(t, FOLD[1], BLACKOUT) * 56,
    distance: lerp(lerp(flatDistance, 21.5, tip), 25, away),
    shiftY: lerp(lerp(LOW, -30, tip), -24, away),
    height: lerp(0, 0.4, tip),
  };
  const picture = scene.render(fold, t, view, (i) => ({
    pop: outBack(ramp(t, POP(i), POP(i) + 0.18)),
    flash: t < FLASH(i) ? 0 : 1 - ramp(t, FLASH(i), FLASH(i) + 0.3),
  }));
  ctx.drawImage(picture, 0, 0, 1920, 1080);
  ctx.globalCompositeOperation = "lighter";
  // Small on purpose: ten flashes a second over a large area is unsafe for photosensitive viewers.
  VIEWS.forEach((_, i) => {
    const age = t - FLASH(i);
    if (age < 0 || age > 0.22) return;
    const [x, y] = scene.spot(i);
    const reach = 200 * (1 - age / 0.44);
    const glow = ctx.createRadialGradient(x, y, 0, x, y, reach);
    glow.addColorStop(0, "#fff");
    glow.addColorStop(0.2, "rgba(255,240,200,.85)");
    glow.addColorStop(1, "rgba(255,160,60,0)");
    ctx.globalAlpha = 1 - age / 0.22;
    ctx.fillStyle = glow;
    ctx.fillRect(x - reach, y - reach, reach * 2, reach * 2);
  });
  ctx.restore();
}

function photo(ctx, i, x, y, width, tilt, light) {
  const height = (width * 2) / 3;
  const rim = width * 0.03;
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(tilt);
  ctx.shadowColor = "rgba(0,0,0,.6)";
  ctx.shadowBlur = 30;
  ctx.shadowOffsetY = 12;
  ctx.fillStyle = "#fff";
  ctx.fillRect(-width / 2 - rim, -height / 2 - rim, width + rim * 2, height + rim * 2);
  ctx.shadowColor = "transparent";
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(photos[i], -width / 2, -height / 2, width, height);
  ctx.fillStyle = `rgba(255,255,255,${light})`;
  ctx.fillRect(-width / 2, -height / 2, width, height);
  ctx.restore();
}

function piles(ctx, t) {
  VIEWS.forEach((_, i) => {
    const age = t - FLASH(i);
    if (age < 0 || t >= SEND(i) + FLIGHT) return;
    const [sx, sy, tilt] = SLOTS[i];
    const [cx, cy] = scene.spot(i);
    const k = out(ramp(age, 0, 0.24));
    const go = ramp(t, SEND(i), SEND(i) + FLIGHT) ** 2;
    // Each photo slides in behind the near edge of the map.
    const target = [BUILD[0] + (i % 2 ? 5.5 : 2.5) * BUILD[2], BUILD[1] + (1.5 + i * 0.55) * BUILD[2]];
    const x = lerp(lerp(cx, sx, k), target[0], go);
    const width = lerp(40, PHOTO, outBack(ramp(age, 0, 0.24))) * (1 - 0.45 * go);
    const lean = tilt + (1 - k) * (i % 2 ? 0.9 : -0.9);
    const reach = width * (0.53 * Math.abs(Math.sin(lean)) + 0.364 * Math.cos(lean));
    const y = Math.max(CEILING + reach, lerp(lerp(cy, sy, k) - Math.sin(k * Math.PI) * 90, target[1], go));
    photo(ctx, i, x, y, width, lean, 1 - ramp(age, 0, 0.3));
  });
}

function map(ctx, t, env) {
  const slide = inOut(ramp(t, RIGHT - 0.02, RIGHT + 0.14));
  const [left, top, tile] = BUILD.map((v, i) => lerp(v, VERDICT[i], slide));
  const size = lerp(tile, LARGE, inOut(ramp(t, PASSED + 0.05, PASSED + 0.3)));
  ctx.save();
  ctx.translate(left, top);
  ctx.fillStyle = "#171b25";
  ctx.strokeStyle = t < PASSED ? "#59627a" : COLOR.win;
  ctx.lineWidth = 6;
  ctx.fillRect(-10, -10, 8 * size + 20, 8 * size + 20);
  ctx.strokeRect(-10, -10, 8 * size + 20, 8 * size + 20);
  if (t >= RIGHT) {
    solve(ctx, t, env, size);
    ctx.restore();
    return;
  }
  ctx.font = `600 46px "${FONT.display}"`;
  ctx.textAlign = "center";
  finder.forEach((source, i) => {
    const x = i % 8;
    const y = Math.floor(i / 8);
    const land = SEND(source) + FLIGHT + noise(i) * 0.05;
    const k = ramp(t, land, land + 0.16);
    ctx.save();
    ctx.translate((x + 0.5) * size, (y + 0.5) * size);
    if (k <= 0) {
      ctx.fillStyle = "#232938";
      ctx.fillRect(-size / 2 + 3, -size / 2 + 3, size - 6, size - 6);
      ctx.fillStyle = "#59627a";
      ctx.fillText("?", 0, 17);
    } else {
      ctx.scale(out(k), 1);
      ctx.drawImage(board, x * TILE, y * TILE, TILE, TILE, -size / 2, -size / 2, size + 0.5, size + 0.5);
      ctx.fillStyle = `rgba(255,210,63,${0.9 * (1 - k)})`;
      ctx.fillRect(-size / 2, -size / 2, size, size);
    }
    ctx.restore();
  });
  if (t > SEND(finder[PEN[1] * 8 + PEN[0]]) + FLIGHT + 0.2) outlinePen(ctx, PEN[0] * size, PEN[1] * size, size);
  ctx.restore();
}

/** The 23 moves it handed in, played back on the map. */
function solve(ctx, t, env, size) {
  const done = Math.floor(ramp(t, ...RUN) * run.steps.length + 1e-6);
  env.drawState(ctx, done ? run.steps[done - 1].state : start, env.sprites, { tile: size, frame: Math.floor(t * 5) });
  outlinePen(ctx, PEN[0] * size, PEN[1] * size, size);
  ctx.strokeStyle = COLOR.gold;
  ctx.lineWidth = 12;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.globalAlpha = 0.9 - 0.45 * ramp(t, PASSED + 0.1, PASSED + 0.5);
  ctx.beginPath();
  for (const [x, y] of [start, ...run.steps.slice(0, done).map((s) => s.state)].map((s) => s.players[0])) ctx.lineTo((x + 0.5) * size, (y + 0.5) * size);
  ctx.stroke();
}
