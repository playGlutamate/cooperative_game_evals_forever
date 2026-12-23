// The "Cooperative Game Evals Forever" logo: an endless track that the four carrots and the three sheep run round,
// over the name. It is type, shapes and the game's own sprites, all drawn in code.
import { drawCarrot, drawSheep } from "./actors.js";
import { inOut, ramp } from "./ease.js";
import { COLOR } from "./theme.js";
import { measure, say } from "./type.js";

export const LOGO = { width: 1200, height: 1000 };
const LOOP = { rx: 470, ry: 245 };
const RUNNERS = [
  { sheep: 3 }, { player: 0 }, { player: 1 }, { sheep: 2 }, { player: 2 }, { sheep: 1 }, { player: 3 },
];

/** A point on the infinity curve, `u` in turns. */
function track(u, rx = LOOP.rx, ry = LOOP.ry) {
  const a = u * Math.PI * 2;
  const d = 1 + Math.sin(a) ** 2;
  return [(rx * Math.cos(a)) / d, (ry * 2 * Math.sin(a) * Math.cos(a)) / d];
}

function trace(ctx, from, to, rx, ry) {
  ctx.beginPath();
  const steps = Math.max(2, Math.ceil(Math.abs(to - from) * 160));
  for (let i = 0; i <= steps; i++) ctx.lineTo(...track(from + ((to - from) * i) / steps, rx, ry));
}

/** Just the loop, centred on the origin. `built` draws it on from 0 to 1. */
export function drawLoop(ctx, { sprites, spin = 0, built = 1, width = 74, size = 150, rx = LOOP.rx, ry = LOOP.ry } = {}) {
  if (built <= 0) return;
  ctx.save();
  ctx.lineCap = ctx.lineJoin = "round";
  const paint = ctx.createLinearGradient(-rx, -ry * 0.5, rx, ry * 0.5);
  paint.addColorStop(0, COLOR.gold);
  paint.addColorStop(0.45, COLOR.hot);
  paint.addColorStop(0.75, "#ff2e63");
  paint.addColorStop(1, COLOR.players[3]);
  const strand = (from, to, cap) => {
    ctx.lineCap = cap;
    for (const [style, extra] of [[paint, 0]]) {
      trace(ctx, from, to, rx, ry);
      ctx.strokeStyle = style;
      ctx.lineWidth = width + extra * (width / 74);
      ctx.stroke();
    }
    trace(ctx, from, to, rx, ry);
    ctx.strokeStyle = "rgba(255, 248, 230, 0.85)";
    ctx.lineWidth = width * 0.07;
    ctx.setLineDash([width * 0.4, width * 0.42]);
    ctx.lineDashOffset = -spin * 2200;
    ctx.stroke();
    ctx.setLineDash([]);
  };
  strand(0, built, "round");
  // Drawn again over the crossing, so one strand clearly passes over the other.
  if (built > 0.3) strand(0.2, 0.3, "butt");
  if (sprites) {
    const runners = RUNNERS.map((who, i) => {
      const u = spin + i / RUNNERS.length;
      const at = u - Math.floor(u);
      const [x, y] = track(at, rx, ry);
      return { ...who, i, at, x, y, dx: track(at + 0.004, rx, ry)[0] - x };
    }).filter(({ at }) => at <= built);
    runners.sort((a, b) => a.y - b.y);
    for (const { sheep, player, i, x, y, dx } of runners) {
      const hop = Math.abs(Math.sin((spin * 26 + i * 0.37) * Math.PI));
      const style = { frame: Math.floor(spin * 60 + i), flip: dx < 0, lift: 0.14 * hop, squash: 0.07 * (1 - hop), tilt: 0.05 * Math.sign(dx) };
      const draw = sheep ? drawSheep : drawCarrot;
      draw(ctx, sprites, x, y - size * 0.3, size * (sheep ? 1.08 : 0.95), sheep ? { value: sheep, ...style } : { player, ...style });
    }
  }
  ctx.restore();
}

/**
 * Draw the logo centred on `x, y`. At scale 1 it is about LOGO.width by LOGO.height.
 * `progress` 0..1 builds it: the name rises in line by line while the track draws itself. 1 is the finished logo.
 * `spin` moves the runners, in laps.
 */
export function drawLogo(ctx, { x, y, scale = 1, progress = 1, sprites, spin = 0.03 }) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.save();
  ctx.translate(0, -210);
  drawLoop(ctx, { sprites, spin, built: inOut(ramp(progress, 0, 1)) });
  ctx.restore();
  say(ctx, progress * 0.9 - 0.1, ["Cooperative Game Evals", "*Forever*"], { x: 0, y: 250, size: 118 });
  ctx.restore();
}

/** The logo as one line for a corner: the loop, then the name. `x, y` is its left end and its middle. */
export function drawLockup(ctx, { x, y, height = 64, spin = 0.03 }) {
  ctx.save();
  ctx.translate(x + height * 0.95, y);
  ctx.scale(height / 490, height / 490);
  drawLoop(ctx, { spin, width: 96 });
  ctx.restore();
  say(ctx, 9, ["Cooperative Game Evals *Forever*"], { x: x + height * 2.15, y: y + height * 0.2, size: height * 0.56, align: "left" });
}

/** Stand-in for the old block lettering, so scenes not yet moved to `say` still load. Delete it with its last caller. */
export function slab(ctx, text, x, y, width, { fill = COLOR.ink, align = "center" } = {}) {
  const size = (100 * width) / measure(ctx, text, 100);
  say(ctx, 9, [text], { x, y, size, align, color: fill === COLOR.paper ? COLOR.ink : fill });
  return size * 0.72;
}
