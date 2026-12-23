import { VIEWS, createBoard3d, inPicture } from "../lib/board3d.js";
import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { backdrop, card, fade, say } from "../lib/type.js";
import { SCENES } from "../timeline.js";

const { start: START, duration: LENGTH } = SCENES.find((scene) => scene.id === "multiview");
const OPEN = 1.12;
const FOLD = [1.18, 1.75];
const POP = (i) => 1.45 + i * 0.02;
const FLASH = (i) => 1.64 + i * 0.08;
const GIVEN = 1.25;
const BLACKOUT = 2.58;
const TASK = 2.78;
const SEND = (i) => BLACKOUT + 0.1 + i * 0.045;
const FLIGHT = 0.18;
const RUN = [3.47, 3.75];
const PASSED = 3.75;
const TILE = 96;
// The flat board: pixels a tile, and how far below the middle of the frame it sits.
const FLAT = 86;
const LOW = -20;
const PEN = [4, 4];
// The map: x, y, tile size.
const MAP = [960 - 4 * 84, 100, 84];

// Where each photo lands: centre x, centre y, tilt. Both piles keep clear of the map and the captions.
const SLOTS = [
  [235, 300, -0.04], [1685, 240, 0.04], [390, 390, 0.03], [1530, 330, -0.03], [225, 480, 0.03],
  [1695, 420, -0.04], [390, 580, -0.04], [1530, 520, 0.04], [235, 680, -0.03], [1685, 640, 0.03],
];
const PHOTO = 340;
// Nothing in flight rises above this, so the title on the left and the name on the right stay clear.
const CEILING = [172, 112];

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
    backdrop(ctx, START + t);
    fade(ctx, 1 - ramp(t, LENGTH - 0.12, LENGTH), (layer) => picture(layer, t, env));
  },
};

function picture(ctx, t, env) {
  if (t > OPEN && t < BLACKOUT + 0.2) {
    fade(ctx, ramp(t, OPEN, OPEN + 0.2) * (1 - ramp(t, BLACKOUT, BLACKOUT + 0.2)), (layer) => board3d(layer, t, env));
  }
  piles(ctx, t);
  if (t >= BLACKOUT) {
    fade(ctx, ramp(t, BLACKOUT, BLACKOUT + 0.2), (layer) => map(layer, t, env));
  }
  say(ctx, t - GIVEN, ["Agent only gets *10 photos*"], { y: 985, size: 80, leave: BLACKOUT - GIVEN });
  say(ctx, t - TASK, ["It must rebuild the map and find the solution"], { y: 880, size: 60, stagger: 0.045 });
  stamp(ctx, t - PASSED, { x: 960, y: 980, passed: true, note: `Map 100% correct, solved in ${run.steps.length} moves` });
  chapter(ctx, t, 2, "3D reconstruction");
  say(ctx, t - 1.2, ["Opus 5.6"], { x: 1824, y: 92, size: 40, align: "right", color: COLOR.quiet });
}

function board3d(ctx, t, env) {
  const fold = ramp(t, ...FOLD);
  const tip = inOut(ramp(t, FOLD[0], FOLD[1] + 0.08));
  const away = inOut(ramp(t, FOLD[1] - 0.2, FOLD[1] + 0.3));
  const leave = ramp(t, BLACKOUT, BLACKOUT + 0.2);
  ctx.save();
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
    distance: lerp(lerp(flatDistance, 23, tip), 26, away),
    shiftY: lerp(lerp(LOW, -60, tip), -60, away),
    height: lerp(0, 0.4, tip),
  };
  const picture = scene.render(fold, t, view, (i) => ({
    pop: outBack(ramp(t, POP(i), POP(i) + 0.18)),
    flash: t < FLASH(i) ? 0 : 1 - ramp(t, FLASH(i), FLASH(i) + 0.3),
  }));
  ctx.drawImage(picture, 0, 0, 1920, 1080);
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
  ctx.shadowColor = "rgba(38,74,120,.3)";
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
    const target = [MAP[0] + (i % 2 ? 5.5 : 2.5) * MAP[2], MAP[1] + (1.5 + i * 0.55) * MAP[2]];
    const x = lerp(lerp(cx, sx, k), target[0], go);
    const width = lerp(40, PHOTO, outBack(ramp(age, 0, 0.24))) * (1 - 0.45 * go);
    const lean = tilt + (1 - k) * (i % 2 ? 0.9 : -0.9);
    const reach = width * (0.53 * Math.abs(Math.sin(lean)) + 0.364 * Math.cos(lean));
    const y = Math.max(CEILING[i % 2] + reach, lerp(lerp(cy, sy, k) - Math.sin(k * Math.PI) * 90, target[1], go));
    photo(ctx, i, x, y, width, lean, 1 - ramp(age, 0, 0.3));
  });
}

function map(ctx, t, env) {
  const [left, top, size] = MAP;
  card(ctx, left - 10, top - 10, 8 * size + 20, 8 * size + 20, () => {
    ctx.translate(left, top);
    if (t < RUN[0]) reveal(ctx, t, size);
    else solve(ctx, t, env, size);
  });
}

/** Every tile is unknown until the photo that shows it lands. */
function reveal(ctx, t, size) {
  ctx.font = `600 44px "${FONT.display}"`;
  ctx.textAlign = "center";
  finder.forEach((source, i) => {
    const x = i % 8;
    const y = Math.floor(i / 8);
    const land = SEND(source) + FLIGHT + noise(i) * 0.05;
    const k = ramp(t, land, land + 0.16);
    ctx.save();
    ctx.translate((x + 0.5) * size, (y + 0.5) * size);
    if (k <= 0) {
      ctx.fillStyle = COLOR.bubble;
      ctx.fillRect(-size / 2 + 3, -size / 2 + 3, size - 6, size - 6);
      ctx.fillStyle = "#a3acba";
      ctx.fillText("?", 0, 17);
    } else {
      ctx.scale(out(k), 1);
      ctx.drawImage(board, x * TILE, y * TILE, TILE, TILE, -size / 2, -size / 2, size + 0.5, size + 0.5);
      ctx.fillStyle = `rgba(255,210,63,${0.6 * (1 - k)})`;
      ctx.fillRect(-size / 2, -size / 2, size, size);
    }
    ctx.restore();
  });
  if (t > SEND(finder[PEN[1] * 8 + PEN[0]]) + FLIGHT + 0.2) outlinePen(ctx, PEN[0] * size, PEN[1] * size, size);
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
