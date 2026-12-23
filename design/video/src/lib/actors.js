// The game's sprites as actors that can squash, tilt and cast a shadow, plus smooth positions between recorded states.
import { inOut, lerp, out } from "./ease.js";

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
 * Where everything is at a fractional `step` of a run. `states[0]` is the start. A sheep that enters the pen
 * slides in and then has `gone` rise from 0 to 1.
 */
export function blend(states, step, pen) {
  const index = Math.min(Math.max(Math.floor(step), 0), states.length - 1);
  const [from, to] = [states[index], states[Math.min(index + 1, states.length - 1)]];
  const k = inOut(Math.min(1, Math.max(0, step - index)));
  const players = from.players.map(([x, y], i) => {
    const [nx, ny] = to.players[i];
    return { x: lerp(x, nx, k), y: lerp(y, ny, k), dx: nx - x, dy: ny - y, k };
  });
  const sheep = from.sheep.map(([x, y, value]) => {
    const [nx, ny] = to.sheep.find((s) => s[2] === value) ?? pen;
    const gone = to.sheep.some((s) => s[2] === value) ? 0 : out(Math.max(0, (k - 0.7) / 0.3));
    return { x: lerp(x, nx, k), y: lerp(y, ny, k), value, gone, moving: x !== nx || y !== ny };
  });
  return { players, sheep, k, index };
}
