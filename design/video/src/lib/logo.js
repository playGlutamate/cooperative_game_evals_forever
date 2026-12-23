// The "Cooperative Game Evals Forever" logo: an endless track that the four carrots and the three sheep run round,
// over the name. It is type, shapes and the game's own sprites, all drawn in code.
import { drawCarrot, drawSheep } from "./actors.js";
import { inOut, out, ramp } from "./ease.js";
import { COLOR, face } from "./theme.js";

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

/** One line of title type. */
export function headline(ctx, text, x, y, size, { fill = COLOR.paper, align = "center" } = {}) {
  ctx.save();
  face(ctx, size);
  ctx.textAlign = align;
  ctx.fillStyle = fill;
  ctx.fillText(text, x, y);
  ctx.restore();
}

/** The logo for a corner: the loop, then the repository name on two lines. `x, y` is its left end and its middle. */
export function drawLockup(ctx, x, y) {
  ctx.save();
  ctx.translate(x + 74, y);
  ctx.scale(0.157, 0.157);
  drawLoop(ctx, { width: 100 });
  ctx.restore();
  headline(ctx, "cooperative_game", x + 172, y - 4, 40, { align: "left" });
  headline(ctx, "_evals_forever", x + 172, y + 40, 40, { align: "left" });
}

/**
 * Draw the logo centred on `x, y`. At scale 1 it is about LOGO.width by LOGO.height.
 * `progress` 0..1 builds it: the name lands line by line while the track draws itself. 1 is the finished logo.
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
  const lines = [["Cooperative", 142, 112, COLOR.paper], ["Game Evals", 318, 196, COLOR.paper], ["Forever", 462, 148, COLOR.hot]];
  lines.forEach(([text, baseline, size, fill], i) => {
    const k = ramp(progress, i * 0.12 + 0.1, i * 0.12 + 0.6);
    if (k <= 0) return;
    ctx.save();
    ctx.globalAlpha *= Math.min(1, k * 2.5);
    ctx.translate(0, baseline - size * 0.35);
    const land = 1 + 0.45 * (1 - out(k));
    ctx.scale(land, land);
    headline(ctx, text, 0, size * 0.35, size, { fill });
    ctx.restore();
  });
  ctx.restore();
}
