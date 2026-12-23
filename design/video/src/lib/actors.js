// The game's sprites as actors that can squash, tilt and cast a shadow, plus smooth positions between recorded states.
import { outlinePen } from "./chapter.js";
import { clamp, inOut, lerp, out } from "./ease.js";
import { COLOR } from "./theme.js";

const pose = (frame) => [((frame % 3) + 3) % 3 % 2, Math.floor((((frame % 3) + 3) % 3) / 2)];

function stand(ctx, x, y, size, { squash = 0, tilt = 0, flip = false, lift = 0, shadow = 0.35, alpha = 1 }, paint) {
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.globalAlpha *= alpha;
  if (shadow > 0) {
    ctx.fillStyle = `rgba(6, 10, 16, ${shadow})`;
    ctx.beginPath();
    ctx.ellipse(x, y + size * 0.36, size * (0.36 - 0.12 * Math.min(1, lift)), size * 0.1, 0, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.translate(x, y + size * 0.4 - lift * size);
  ctx.rotate(tilt);
  ctx.scale((flip ? -1 : 1) * (1 + squash), 1 - squash);
  ctx.translate(0, -size * 0.4);
  paint();
  ctx.restore();
}

/** Draw a carrot centred on `x, y`. `player` picks the colour. */
export function drawCarrot(ctx, sprites, x, y, size, { player = 0, frame = 0, ...style } = {}) {
  const [column, row] = pose(frame);
  stand(ctx, x, y, size, style, () =>
    ctx.drawImage(sprites.carrots[player], column * 64, row * 64, 64, 64, -size / 2, -size / 2, size, size));
}

/** Draw a numbered sheep centred on `x, y`. The number is never mirrored. */
export function drawSheep(ctx, sprites, x, y, size, { value = 3, frame = 0, flip = false, ...style } = {}) {
  const [column, row] = pose(frame);
  stand(ctx, x, y, size, style, () => {
    ctx.save();
    if (flip) ctx.scale(-1, 1);
    ctx.drawImage(sprites.sheep, column * 128, row * 128, 128, 128, -size / 2, -size / 2, size, size);
    ctx.restore();
    const cell = 2 * value - 1 + (((frame % 2) + 2) % 2);
    ctx.drawImage(sprites.digits, (cell % 4) * 128, Math.floor(cell / 4) * 128, 128, 128, -size / 2, -size / 2, size, size);
  });
}

/**
 * Where everything is at a fractional `step` of a run. `states[0]` is the start. A sheep that leaves the board, into
 * the pen or a hole, slides there and then has `gone` rise from 0 to 1. Works by direction, so numbers may repeat.
 */
export function blend(states, step) {
  const index = Math.min(Math.max(Math.floor(step), 0), states.length - 1);
  const [from, to] = [states[index], states[Math.min(index + 1, states.length - 1)]];
  const k = inOut(clamp(step - index));
  const players = from.players.map(([x, y], i) => {
    const [nx, ny] = to.players[i];
    return { x: lerp(x, nx, k), y: lerp(y, ny, k), dx: nx - x, dy: ny - y, k };
  });
  const mover = players.find((p) => p.dx || p.dy) ?? { dx: 0, dy: 0 };
  const sheep = from.sheep.map(([x, y, value]) => {
    if (to.sheep.some((s) => s[0] === x && s[1] === y && s[2] === value)) return { x, y, value, gone: 0, moving: false };
    const [nx, ny] = [x + mover.dx, y + mover.dy];
    const gone = to.sheep.some((s) => s[0] === nx && s[1] === ny) ? 0 : out(clamp((k - 0.7) / 0.3));
    return { x: lerp(x, nx, k), y: lerp(y, ny, k), value, gone, moving: true };
  });
  return { players, sheep, holes: (k < 0.7 ? from : to).holes ?? [], k, index };
}

/** Draws a run at a fractional `step`, from the canvas origin. `art` is from loadHoleArt, for levels with holes. */
export function drawRun(ctx, sprites, states, step, { tile, frame = 0, art }) {
  const { grid } = states[0];
  grid.forEach((row, y) => [...row].forEach((cell, x) => drawCell(ctx, sprites, cell, x * tile, y * tile, tile, (x + y) % 2)));
  const scene = blend(states, step);
  for (const [x, y, depth] of scene.holes) drawHole(ctx, art, x * tile, y * tile, tile, depth);
  const cast = [...scene.sheep, ...scene.players.map((one, player) => ({ ...one, player }))].sort((a, b) => a.y - b.y);
  for (const { x, y, value, player, gone = 0, dx } of cast) {
    const [cx, cy] = [(x + 0.5) * tile, (y + 0.5) * tile];
    if (gone > 0.85) continue;
    if (value) drawSheep(ctx, sprites, cx, cy, tile * 1.12 * (1 - gone), { value, frame });
    else drawCarrot(ctx, sprites, cx, cy, tile * 1.1, { player, frame, flip: dx < 0 });
  }
}

/** One cell of the ground, in the game's colours. The pen always has its yellow outline. */
export function drawCell(ctx, sprites, cell, x, y, size, odd) {
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = cell === "~" ? COLOR.water : odd ? COLOR.grass : "#458549";
  ctx.fillRect(x, y, size + 0.5, size + 0.5);
  const art = { "#": sprites.wall, P: sprites.pen }[cell];
  if (art) ctx.drawImage(art, 0, 0, 128, 128, x, y, size, size);
  if (cell === "P") outlinePen(ctx, x, y, size);
  ctx.restore();
}

export function drawHole(ctx, art, x, y, size, depth) {
  ctx.save();
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(art.hole, 0, 0, 128, 128, x, y, size, size);
  const cell = 2 * depth - 1;
  ctx.drawImage(art.digits, (cell % 4) * 128, Math.floor(cell / 4) * 128, 128, 128, x, y, size, size);
  ctx.restore();
}

/** The hole that the fourth challenge gives the agent, and white digits to read on it. */
export async function loadHoleArt(env) {
  const hole = await env.image(`${env.LEVEL}/derived_tasks/add_hole_mechanic/task/workspace/art/hole.png`);
  const digits = document.createElement("canvas");
  digits.width = env.sprites.digits.width;
  digits.height = env.sprites.digits.height;
  const ctx = digits.getContext("2d");
  ctx.drawImage(env.sprites.digits, 0, 0);
  ctx.globalCompositeOperation = "source-in";
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, digits.width, digits.height);
  return { hole, digits };
}
