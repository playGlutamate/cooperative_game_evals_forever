import { clamp, inOut, lerp, noise, out, outBack, ramp } from "./ease.js";
import { COLOR, FONT } from "./theme.js";

const MOVES = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };

export const alpha = (hex, a) => hex + Math.round(clamp(a) * 255).toString(16).padStart(2, "0");

export function type(ctx, text, x, y, size, { color = COLOR.paper, font = FONT.display, weight = 400, align = "left", glow, stroke } = {}) {
  ctx.save();
  ctx.font = `${weight} ${size}px "${font}"`;
  ctx.textAlign = align;
  if (stroke) {
    ctx.lineJoin = "round";
    ctx.lineWidth = stroke;
    ctx.strokeStyle = COLOR.ink;
    ctx.strokeText(text, x, y);
  }
  if (glow) {
    ctx.shadowColor = glow;
    ctx.shadowBlur = size * 0.35;
  }
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
  ctx.restore();
}

/** The numbered title every challenge opens with: slams in at centre, then docks top left. */
export function challengeTitle(ctx, t, number, verb) {
  const dock = inOut(ramp(t, 0.75, 1.05));
  ctx.save();
  ctx.font = `100px "${FONT.display}"`;
  const fit = Math.min(220, 172800 / (ctx.measureText(number + verb).width + 32));
  ctx.restore();
  const size = lerp(fit, 84, dock) * lerp(2.4, 1, outBack(ramp(t, 0, 0.35)));
  ctx.save();
  ctx.globalAlpha = ramp(t, 0, 0.08);
  ctx.font = `${size}px "${FONT.display}"`;
  const gap = size * 0.32;
  const first = ctx.measureText(number).width;
  const total = first + gap + ctx.measureText(verb).width;
  const x = lerp(960 - total / 2, 96, dock);
  const y = lerp(540 + size * 0.36, 150, dock);
  type(ctx, number, x, y, size, { color: COLOR.hot, glow: COLOR.hot, stroke: size * 0.14 });
  type(ctx, verb, x + first + gap, y, size, { stroke: size * 0.14 });
  ctx.restore();
}

/** A radial burst of streaks and chips. `k` runs 0 to 1. */
export function burst(ctx, x, y, k, { color = COLOR.gold, count = 26, reach = 260, seed = 1, size = 16 } = {}) {
  if (k <= 0 || k >= 1) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.globalAlpha = 1 - k ** 2;
  ctx.strokeStyle = color;
  ctx.lineWidth = size * 0.6 * (1 - k);
  ctx.beginPath();
  ctx.arc(0, 0, reach * 0.8 * out(k), 0, Math.PI * 2);
  ctx.stroke();
  for (let i = 0; i < count; i++) {
    const angle = noise(seed + i) * Math.PI * 2;
    const far = reach * (0.35 + 0.9 * noise(seed + i + 50)) * out(k);
    const side = size * (0.5 + noise(seed + i + 90)) * (1 - k * 0.6);
    ctx.fillStyle = i % 3 ? color : COLOR.paper;
    ctx.fillRect(Math.cos(angle) * far - side / 2, Math.sin(angle) * far + 120 * k * k - side / 2, side, side);
  }
  ctx.restore();
}

export function shake(t, hits) {
  let x = 0;
  let y = 0;
  for (const [at, power] of hits) {
    const k = ramp(t, at, at + 0.35);
    if (t < at || k >= 1) continue;
    x += Math.sin(t * 91 + at) * power * (1 - k) ** 2;
    y += Math.cos(t * 113 + at) * power * (1 - k) ** 2;
  }
  return [x, y];
}

/** Dark stage with streaks that never stop moving. */
export function backdrop(ctx, t, tint = COLOR.hot, strength = 0.12) {
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(-60, -60, 2040, 1200);
  ctx.save();
  ctx.transform(1, 0, -0.35, 1, 0, 0);
  for (let i = 0; i < 34; i++) {
    const speed = 500 + 1500 * noise(i + 7);
    const length = 160 + 520 * noise(i + 31);
    const x = ((noise(i) * 3200 + t * speed) % 3200) - 500;
    ctx.fillStyle = alpha(tint, strength * (0.3 + noise(i + 63)));
    ctx.fillRect(x, noise(i + 11) * 1080, length, 2 + 5 * noise(i + 5));
  }
  ctx.restore();
}

/** How many recorded moves have started at `t`, and how far the latest one has got. */
export function moveAt(t, times, length = 0.2) {
  let n = 0;
  while (n < times.length && t >= times[n]) n++;
  if (!n) return { n: 0, k: 1 };
  const gap = (times[n] ?? Infinity) - times[n - 1];
  return { n, k: ramp(t, times[n - 1], times[n - 1] + Math.min(length, gap * 0.85)) };
}

const stateAfter = (run, n) => (n ? run.steps[n - 1].state : run.initial_state);

/**
 * The recorded state after `n` moves, with the last move `k` of the way through. A move that changed nothing shows
 * as a small bump. Sheep are matched by value, so this fits levels where each value is used once.
 */
export function tween(run, n, k) {
  const after = stateAfter(run, n);
  if (!n || k >= 1) return after;
  const before = stateAfter(run, n - 1);
  const { name, player } = run.steps[n - 1].action;
  const [dx, dy] = MOVES[name];
  const e = out(k);
  const players = after.players.map(([x, y], i) => {
    const [px, py] = before.players[i];
    if (i !== player || px !== x || py !== y) return [lerp(px, x, e), lerp(py, y, e)];
    const bump = 0.16 * Math.sin(Math.PI * k);
    return [x + dx * bump, y + dy * bump];
  });
  const sheep = before.sheep.map(([x, y, value]) => {
    const next = after.sheep.find((s) => s[2] === value) ?? [x + dx, y + dy];
    return [lerp(x, next[0], e), lerp(y, next[1], e), value];
  });
  return { ...after, players, sheep };
}

function wrap(ctx, text, width) {
  const lines = [""];
  for (const word of text.split(" ")) {
    const longer = lines.at(-1) ? `${lines.at(-1)} ${word}` : word;
    if (ctx.measureText(longer).width > width && lines.at(-1)) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  return lines;
}

/** A recorded message in its speaker's colour, with a tail that points at the speaker. */
export function bubble(ctx, { text, player, x, y, width, target, enter, size = 46 }) {
  if (enter <= 0) return;
  const color = COLOR.players[player];
  ctx.save();
  ctx.globalAlpha *= clamp(enter * 3);
  ctx.font = `700 ${size}px "${FONT.body}"`;
  const lines = wrap(ctx, text, width - 176);
  const height = Math.max(116, lines.length * size * 1.16 + 48);
  const pop = lerp(0.7, 1, outBack(clamp(enter)));
  ctx.translate(x + width / 2, y + height / 2);
  ctx.scale(pop, pop);
  ctx.translate(-width / 2, -height / 2);

  const tx = target[0] - x;
  const ty = target[1] - y;
  const root = clamp(tx, 70, width - 70);
  ctx.shadowColor = "#000000aa";
  ctx.shadowBlur = 30;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(root - 30, 10);
  ctx.lineTo(tx, ty);
  ctx.lineTo(root + 30, 10);
  ctx.fill();
  ctx.beginPath();
  ctx.roundRect(-7, -7, width + 14, height + 14, 30);
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.fillStyle = COLOR.paper;
  ctx.beginPath();
  ctx.roundRect(0, 0, width, height, 24);
  ctx.fill();

  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.roundRect(20, height / 2 - 40, 92, 80, 18);
  ctx.fill();
  type(ctx, `P${player + 1}`, 66, height / 2 + 17, 46, { color: COLOR.ink, align: "center" });
  const top = height / 2 - ((lines.length - 1) * size * 1.16) / 2 + size * 0.34;
  lines.forEach((line, i) => type(ctx, line, 136, top + i * size * 1.16, size, { color: COLOR.ink, font: FONT.body, weight: 700 }));
  ctx.restore();
}
