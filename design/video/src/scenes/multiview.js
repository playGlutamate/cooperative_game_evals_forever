import { backdrop, burst, display, shake, slam, title, vignette } from "../lib/cursor.js";
import { clamp, inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { VIEWS, createBoard3d, inPicture } from "../lib/board3d.js";
import { COLOR } from "../lib/theme.js";
import { BEAT } from "../timeline.js";

const at = (beat) => beat * BEAT;
const FOLD = [0.6, 1.55];
const POP = (i) => at(3.75) + i * 0.025;
const FLASH = (i) => at(4.25) + i * (BEAT / 4);
const BLACKOUT = at(7);
const SEND = (i) => at(7.2) + i * (BEAT / 6);
const FLIGHT = 0.16;
const RIGHT = at(9);
const SOLVED = at(10);
const TILE = 96;
// The map is built in the middle, then moves left to make room for the verdict. x, y, tile size.
const BUILD = [960 - 4 * 84, 194, 84];
const VERDICT = [96, 206, 96];

// Where each photo lands: centre x, centre y, tilt. The board stands between the two piles.
const SLOTS = [
  [215, 330, -0.07], [1700, 200, 0.06], [440, 415, 0.05], [1480, 330, -0.05], [205, 555, 0.05],
  [1715, 455, -0.06], [440, 640, -0.06], [1490, 580, 0.06], [215, 790, -0.04], [1705, 705, 0.05],
];
const PHOTO = 350;

let start;
let run;
let photos;
let scene;
let board;
let finder;

export default {
  id: "multiview",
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
    const fold = ramp(t, ...FOLD);
    const tip = inOut(ramp(t, FOLD[0], FOLD[1] + 0.1));
    const away = inOut(ramp(t, at(3.7), at(4.7)));
    backdrop(ctx, t, 960, 560, t < BLACKOUT ? "#2b6cb8" : t < RIGHT ? COLOR.hot : COLOR.win, 0.25 + 0.7 * Math.sin(ramp(t, 0.6, 2) * Math.PI));

    ctx.save();
    shake(ctx, t - 0.2, 14, 0.25);
    shake(ctx, t - at(3), 20);
    shake(ctx, t - RIGHT, 16);
    shake(ctx, t - SOLVED, 26);
    if (t < BLACKOUT + 0.2) board3d(ctx, t, env, fold, tip, away);
    if (t >= BLACKOUT) map(ctx, t, env);
    piles(ctx, t);
    ctx.restore();
    vignette(ctx, 0.45);

    const veil = 1 - ramp(t, 0.68, 0.9);
    ctx.fillStyle = `rgba(11,13,18,${0.45 * veil})`;
    ctx.fillRect(0, 0, 1920, 1080);

    if (t < BLACKOUT + 0.05) {
      slam(ctx, t, [["THE AI GETS ", COLOR.paper], ["10 PHOTOS", COLOR.gold]], 960, 975, 104, at(4.5), { align: "center" });
    }
    const words = 1010;
    if (t >= BLACKOUT + 0.05 && t < RIGHT) {
      slam(ctx, t, [["IT REBUILDS ", COLOR.paper], ["THE MAP", COLOR.gold]], 960, 975, 104, BLACKOUT + 0.05, { align: "center" });
    }
    if (t >= RIGHT) {
      burst(ctx, t - SOLVED, 1400, 740, { count: 100, reach: 1100, size: 30, life: 1.1, seed: 9 });
      slam(ctx, t, [["MAP ", COLOR.paper], ["100%", COLOR.win]], words, 400, 124, RIGHT);
      slam(ctx, t, [["RIGHT", COLOR.paper]], words, 535, 124, RIGHT + 0.06);
      slam(ctx, t, [["SOLVED", COLOR.win]], words, 800, 190, SOLVED, { from: 3, tilt: -0.05 });
      const flash = t >= SOLVED ? 1 - ramp(t, SOLVED, SOLVED + 0.16) : (1 - ramp(t, RIGHT, RIGHT + 0.12)) * 0.5;
      ctx.fillStyle = `rgba(255,255,255,${0.7 * flash})`;
      ctx.fillRect(0, 0, 1920, 1080);
    }
    title(ctx, t, 2, "SEE IT IN 3D");
  },
};

function board3d(ctx, t, env, fold, tip, away) {
  const leave = ramp(t, BLACKOUT, BLACKOUT + 0.2);
  ctx.save();
  ctx.globalAlpha = 1 - leave;
  if (t < FOLD[0]) {
    ctx.translate(960 - 448, 540 - 448);
    env.drawState(ctx, start, env.sprites, { tile: 112 });
    ctx.restore();
    return;
  }
  // 112 px a tile straight down is where drawState leaves off.
  const flatDistance = 1080 / 112 / 2 / Math.tan((35 * Math.PI) / 360);
  const view = {
    pitch: lerp(lerp(90, 33, tip), 44, away) + 40 * leave,
    turn: lerp(0, -38, tip) + ramp(t, FOLD[1], BLACKOUT) * 62,
    distance: lerp(lerp(flatDistance, 13.6, tip), 21.5, away),
    shiftY: lerp(lerp(0, 40, tip), -45, away),
    height: lerp(0, 0.4, tip),
  };
  const picture = scene.render(fold, t, view, (i) => ({
    pop: outBack(ramp(t, POP(i), POP(i) + 0.22)),
    flash: t < FLASH(i) ? 0 : 1 - ramp(t, FLASH(i), FLASH(i) + 0.3),
  }));
  ctx.drawImage(picture, 0, 0, 1920, 1080);
  ctx.globalCompositeOperation = "lighter";
  // Small on purpose: eight flashes a second over a large area is unsafe for photosensitive viewers.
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
    const k = out(ramp(age, 0, 0.34));
    const go = ramp(t, SEND(i), SEND(i) + FLIGHT) ** 2;
    const target = [BUILD[0] + 4 * BUILD[2], BUILD[1] + 4 * BUILD[2]];
    const x = lerp(lerp(cx, sx, k), target[0], go);
    const y = lerp(lerp(cy, sy, k) - Math.sin(k * Math.PI) * 90, target[1], go);
    const width = lerp(40, PHOTO, outBack(ramp(age, 0, 0.34))) * (1 - 0.8 * go);
    photo(ctx, i, x, y, width, tilt + (1 - k) * (i % 2 ? 0.9 : -0.9) + Math.sin(t * 3 + i) * 0.012, 1 - ramp(age, 0, 0.3));
  });
}

function map(ctx, t, env) {
  const slide = out(ramp(t, RIGHT, RIGHT + 0.25));
  const [left, top, size] = BUILD.map((v, i) => lerp(v, VERDICT[i], slide));
  const enter = outBack(ramp(t, BLACKOUT, BLACKOUT + 0.25));
  ctx.save();
  ctx.translate(left + 4 * size, top + 4 * size);
  const beat = 1 + 0.03 * ramp(t, SOLVED, SOLVED + 0.94) + 0.05 * (t >= RIGHT ? 1 - ramp(t, RIGHT, RIGHT + 0.25) : 0);
  ctx.scale(enter * beat, enter * beat);
  ctx.translate(-4 * size, -4 * size);
  ctx.shadowColor = t < RIGHT ? COLOR.hot : COLOR.win;
  ctx.shadowBlur = 70;
  ctx.fillStyle = "#171b25";
  ctx.fillRect(-10, -10, 8 * size + 20, 8 * size + 20);
  ctx.shadowColor = "transparent";
  ctx.strokeStyle = t < RIGHT ? COLOR.hot : COLOR.win;
  ctx.lineWidth = 6;
  ctx.strokeRect(-10, -10, 8 * size + 20, 8 * size + 20);
  if (t >= RIGHT) {
    solve(ctx, t, env, size);
    ctx.restore();
    return;
  }
  ctx.font = display(46);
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
      const zoom = lerp(1.7, 1, outBack(k));
      ctx.scale(zoom * clamp(k * 3), zoom);
      ctx.drawImage(board, x * TILE, y * TILE, TILE, TILE, -size / 2, -size / 2, size + 0.5, size + 0.5);
      ctx.fillStyle = `rgba(255,210,63,${0.9 * (1 - k)})`;
      ctx.fillRect(-size / 2, -size / 2, size, size);
    }
    ctx.restore();
  });
  ctx.restore();
}

/** Its own 23 moves, played back on the map between the two stamps. */
function solve(ctx, t, env, size) {
  const done = Math.floor(ramp(t, RIGHT + 0.03, SOLVED) * run.steps.length + 1e-6);
  env.drawState(ctx, done ? run.steps[done - 1].state : start, env.sprites, { tile: size, frame: Math.floor(t * 5) });
  ctx.strokeStyle = COLOR.gold;
  ctx.lineWidth = 12;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.globalAlpha = 0.9 - 0.45 * ramp(t, SOLVED + 0.1, SOLVED + 0.5);
  ctx.beginPath();
  for (const [x, y] of [start, ...run.steps.slice(0, done).map((s) => s.state)].map((s) => s.players[0])) ctx.lineTo((x + 0.5) * size, (y + 0.5) * size);
  ctx.stroke();
}
