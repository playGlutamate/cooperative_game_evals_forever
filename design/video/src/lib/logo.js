// The "Cooperative Game Evals Forever" logo: an endless track that the four carrots and the three sheep run round,
// over the name. It is type, shapes and the game's own sprites, all drawn in code.
import { drawCarrot, drawSheep } from "./actors.js";
import { clamp, inOut, outBack, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";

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
    for (const [style, extra] of [[COLOR.ink, 26], [paint, 0]]) {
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

/** Bungee text scaled to `width`, with a hard drop so it stands off the page. Returns its cap height. */
export function slab(ctx, text, x, y, width, { fill = COLOR.paper, drop = 0.07, side = "#3a1206", outline = COLOR.ink, align = "center" } = {}) {
  ctx.save();
  ctx.font = `100px "${FONT.display}"`;
  const size = (100 * width) / ctx.measureText(text).width;
  ctx.font = `${size}px "${FONT.display}"`;
  ctx.textAlign = align;
  ctx.lineJoin = "round";
  const depth = size * drop;
  ctx.lineWidth = size * 0.12;
  ctx.strokeStyle = outline;
  ctx.strokeText(text, x, y + depth);
  ctx.strokeText(text, x, y);
  ctx.fillStyle = side;
  for (let d = depth; d > 0; d -= 2) ctx.fillText(text, x, y + d);
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
  ctx.restore();
  return size * 0.72;
}

/**
 * Draw the logo centred on `x, y`. At scale 1 it is about LOGO.width by LOGO.height.
 * `progress` 0..1 builds it: the name slams in line by line while the track draws itself. 1 is the finished logo.
 * `spin` moves the runners, in laps.
 */
export function drawLogo(ctx, { x, y, scale = 1, progress = 1, sprites, spin = 0.03 }) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.save();
  ctx.translate(0, -210);
  drawLoop(ctx, { sprites, spin, built: inOut(ramp(progress, 0.05, 0.7)) });
  ctx.restore();
  const lines = [
    ["COOPERATIVE", 130, 760, COLOR.paper, "#4a4c58"],
    ["GAME EVALS", 284, 1080, COLOR.paper, "#4a4c58"],
    ["FOREVER", 420, 720, COLOR.hot, "#7d1f04"],
  ];
  lines.forEach(([text, baseline, width, fill, side], i) => {
    const k = ramp(progress, i * 0.14, i * 0.14 + 0.3);
    if (k <= 0) return;
    ctx.save();
    ctx.globalAlpha = clamp(k * 4);
    ctx.translate(0, baseline - 40);
    const size = 1 + (1 - outBack(k)) * 0.9;
    ctx.scale(size, size);
    slab(ctx, text, 0, 40, width, { fill, side });
    ctx.restore();
  });
  ctx.restore();
}

/** A one-line corner mark: the small loop and the name, starting at `x` with its middle on `y`. */
export function drawBug(ctx, { x, y, spin = 0, alpha = 1 }) {
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.save();
  ctx.translate(x + 52, y);
  drawLoop(ctx, { spin, width: 13, rx: 50, ry: 26 });
  ctx.restore();
  ctx.font = `30px "${FONT.display}"`;
  ctx.textBaseline = "middle";
  ctx.lineWidth = 8;
  ctx.lineJoin = "round";
  ctx.strokeStyle = COLOR.ink;
  let left = x + 124;
  for (const [text, fill] of [["COOPERATIVE GAME EVALS ", COLOR.paper], ["FOREVER", COLOR.hot]]) {
    ctx.strokeText(text, left, y + 2);
    ctx.fillStyle = fill;
    ctx.fillText(text, left, y + 2);
    left += ctx.measureText(text).width;
  }
  ctx.restore();
}
