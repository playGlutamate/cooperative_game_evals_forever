// The mouse pointer, plus the title, caption and backdrop that `play` and `multiview` share.
import { clamp, inOut, lerp, noise, out, outBack, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";

const TAU = Math.PI * 2;
export const display = (size) => `${size}px "${FONT.display}"`;

/** Big type with a hard drop edge. `parts` is a list of [text, colour] drawn on one line. */
export function type(ctx, parts, x, y, size, { align = "left", edge = COLOR.ink, drop = size * 0.055 } = {}) {
  ctx.save();
  ctx.font = display(size);
  ctx.textBaseline = "alphabetic";
  ctx.lineJoin = "round";
  const width = parts.reduce((sum, [text]) => sum + ctx.measureText(text).width, 0);
  const from = align === "center" ? x - width / 2 : align === "right" ? x - width : x;
  for (const pass of ["edge", "fill"]) {
    let at = from;
    for (const [text, colour] of parts) {
      if (pass === "edge") {
        ctx.strokeStyle = ctx.fillStyle = edge;
        ctx.lineWidth = size * 0.16;
        ctx.strokeText(text, at, y);
        ctx.strokeText(text, at, y + drop);
      } else {
        ctx.fillStyle = colour;
        ctx.fillText(text, at, y);
      }
      at += ctx.measureText(text).width;
    }
  }
  ctx.restore();
  return width;
}

/** The challenge title: slams in at the centre, then docks at the top left. */
export function title(ctx, t, number, verb) {
  const parts = [[`${number} `, COLOR.hot], [verb, COLOR.paper]];
  ctx.save();
  ctx.font = display(100);
  const unit = ctx.measureText(`${number} ${verb}`).width / 100;
  const big = Math.min(220, 1728 / unit);
  const dock = inOut(ramp(t, 0.75, 1.05));
  const slam = lerp(2.6, 1, outBack(ramp(t, 0, 0.35)));
  const size = lerp(big * slam, 84, dock);
  const x = lerp(960 - (unit * size) / 2, 96, dock);
  ctx.globalAlpha = ramp(t, 0, 0.08);
  type(ctx, parts, x, lerp(540 + size * 0.36, 150, dock), size);
  ctx.restore();
}

/** Words that slam in one after another, one line each. `rows` is [parts, x, y, size, start]. */
export function slam(ctx, t, parts, x, y, size, start, options = {}) {
  if (t < start) return;
  const k = ramp(t, start, start + 0.22);
  ctx.save();
  ctx.translate(x, y - size * 0.36);
  const zoom = lerp(options.from ?? 1.9, 1, outBack(k));
  ctx.scale(zoom, zoom);
  ctx.rotate(options.tilt ?? 0);
  ctx.globalAlpha *= clamp(k * 4);
  type(ctx, parts, 0, size * 0.36, size, options);
  ctx.restore();
}

/** Dark stage with a coloured glow and streaks that rush outwards from (x, y). */
export function backdrop(ctx, t, x, y, glow, energy = 0.4) {
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(0, 0, 1920, 1080);
  const light = ctx.createRadialGradient(x, y, 60, x, y, 1150);
  light.addColorStop(0, glow);
  light.addColorStop(1, "rgba(11,13,18,0)");
  ctx.save();
  ctx.globalAlpha = 0.42;
  ctx.fillStyle = light;
  ctx.fillRect(0, 0, 1920, 1080);
  ctx.restore();
  ctx.save();
  ctx.translate(x, y);
  ctx.lineCap = "round";
  for (let i = 0; i < 90; i++) {
    const life = (noise(i + 5) + t * (0.35 + noise(i + 40) * 0.6)) % 1;
    const angle = noise(i) * TAU;
    const near = 380 + life ** 2 * 1100;
    const length = 30 + life * 220 * energy;
    ctx.globalAlpha = Math.sin(life * Math.PI) * 0.5 * energy;
    ctx.strokeStyle = i % 5 ? COLOR.paper : COLOR.hot;
    ctx.lineWidth = 1.5 + life * 3;
    ctx.beginPath();
    ctx.moveTo(Math.cos(angle) * near, Math.sin(angle) * near);
    ctx.lineTo(Math.cos(angle) * (near + length), Math.sin(angle) * (near + length));
    ctx.stroke();
  }
  ctx.restore();
}

export function vignette(ctx, strength = 0.55) {
  const shade = ctx.createRadialGradient(960, 540, 560, 960, 540, 1180);
  shade.addColorStop(0, "rgba(5,6,9,0)");
  shade.addColorStop(1, `rgba(5,6,9,${strength})`);
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, 1920, 1080);
}

/** Bits that burst from a point. `age` is seconds since the burst. */
export function burst(ctx, age, x, y, { count = 40, reach = 700, size = 20, life = 0.9, colours = [COLOR.gold, COLOR.hot, COLOR.paper, COLOR.win], seed = 1 } = {}) {
  if (age < 0 || age > life) return;
  const k = age / life;
  ctx.save();
  for (let i = 0; i < count; i++) {
    const angle = noise(seed + i) * TAU;
    const far = out(k) * reach * (0.25 + 0.75 * noise(seed + i + 90));
    ctx.save();
    ctx.translate(x + Math.cos(angle) * far, y + Math.sin(angle) * far + 500 * k * k);
    ctx.rotate(noise(seed + i + 33) * TAU + k * 9);
    ctx.globalAlpha = 1 - k ** 3;
    ctx.fillStyle = colours[i % colours.length];
    const s = size * (0.5 + noise(seed + i + 60));
    ctx.fillRect(-s / 2, -s / 3, s, s * 0.66);
    ctx.restore();
  }
  ctx.restore();
}

/** A deterministic camera shake that dies out. Call inside save/restore. */
export function shake(ctx, age, power, life = 0.35) {
  if (age < 0 || age > life) return;
  const fade = (1 - age / life) ** 2 * power;
  const tick = Math.floor(age * 60);
  ctx.translate((noise(tick + 7) - 0.5) * 2 * fade, (noise(tick + 77) - 0.5) * 2 * fade);
}

export function ripple(ctx, age, x, y, reach = 95, colour = COLOR.hot) {
  if (age < 0 || age > 0.4) return;
  const k = age / 0.4;
  ctx.save();
  ctx.strokeStyle = colour;
  ctx.globalAlpha = 1 - k;
  ctx.lineWidth = lerp(16, 2, k);
  ctx.beginPath();
  ctx.arc(x, y, 14 + out(k) * reach, 0, TAU);
  ctx.stroke();
  ctx.restore();
}

/** An arrow whose tip is at (x, y). `press` is 0..1. */
export function cursor(ctx, x, y, press, size = 92) {
  ctx.save();
  ctx.translate(x, y);
  const s = (size / 24) * (1 - 0.22 * press);
  ctx.scale(s, s);
  ctx.beginPath();
  for (const [px, py] of [[0, 0], [0, 20], [4.6, 15.8], [7.8, 23], [11.4, 21.4], [8.3, 14.4], [14.4, 14.2]]) ctx.lineTo(px, py);
  ctx.closePath();
  ctx.lineJoin = "round";
  ctx.shadowColor = "rgba(0,0,0,.55)";
  ctx.shadowBlur = 18;
  ctx.shadowOffsetY = 10 * (1 - press);
  ctx.strokeStyle = COLOR.ink;
  ctx.lineWidth = 3.4;
  ctx.stroke();
  ctx.shadowColor = "transparent";
  ctx.fillStyle = press > 0.4 ? COLOR.hot : COLOR.paper;
  ctx.fill();
  ctx.restore();
}
