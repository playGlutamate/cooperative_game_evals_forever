import { clamp, inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { backdrop, burst, cursor, display, ripple, shake, slam, title, type, vignette } from "../lib/cursor.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BEAT } from "../timeline.js";

const SCREEN = { x: 948, y: 86, scale: 1.09 };
const TILE = 96;
const LOST = 17;
const WIN = 41;
const at = (beat) => beat * BEAT;

// [click number, time]. Clicks between two marks are spread evenly.
const MARKS = [[1, at(2)], [2, at(2.5)], [3, at(3)], [9, at(3.75)], [10, at(3.9)], [LOST, at(4.6)], [18, at(5)], [WIN, at(6)]];
const TIMES = Array.from({ length: WIN + 1 }, (_, i) => {
  const next = MARKS.findIndex(([n]) => n >= i);
  if (next < 1) return MARKS[0][1];
  const [[n0, t0], [n1, t1]] = [MARKS[next - 1], MARKS[next]];
  return lerp(t0, t1, (i - n0) / (n1 - n0));
});
// Said right after click 9 and click 17 in transcript.jsonl.
const THOUGHTS = [
  { from: TIMES[9], to: TIMES[LOST], size: 60, lines: ["Correction: sheep get", "pushed, not collected."] },
  { from: TIMES[LOST], to: at(6), size: 68, lines: ["...so I'll try 3, 2, 1."] },
];

let run;

/** The state while click `n` plays out: `k` runs 0 to 1. Undo and restart jump. */
function between(n, k) {
  const before = n > 1 ? run.steps[n - 2].state : run.initial_state;
  const { state, action } = run.steps[n - 1];
  if (k >= 1 || action.name === "undo" || action.name === "restart") return state;
  const step = out(k);
  const [px, py] = before.players[0];
  const [qx, qy] = state.players[0];
  const pen = state.grid.flatMap((row, y) => (row.includes("P") ? [[row.indexOf("P"), y]] : []))[0];
  const sheep = before.sheep.map(([x, y, value]) => {
    const [tx, ty] = state.sheep.find((s) => s[2] === value) ?? pen;
    return [lerp(x, tx, step), lerp(y, ty, step), value];
  });
  return { ...state, sheep, players: [[lerp(px, qx, step), lerp(py, qy, step)]] };
}

function button(ctx, [left, top, right, bottom], text, fill, ink) {
  ctx.fillStyle = fill;
  ctx.fillRect(left, top, right - left, bottom - top);
  ctx.fillStyle = ink;
  ctx.font = `700 32px "${FONT.body}"`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, (left + right) / 2, (top + bottom) / 2 + 2);
}

function gameWindow(ctx, t, n, env) {
  const { x, y, scale } = SCREEN;
  const w = 768 * scale;
  const h = 864 * scale;
  const status = n ? run.steps[n - 1].state.status : "playing";
  const enter = out(ramp(t, 0, 0.45));
  ctx.save();
  ctx.translate(lerp(700, 0, enter), 0);
  ctx.shadowColor = status === "won" ? COLOR.win : status === "lost" ? COLOR.fail : COLOR.hot;
  ctx.shadowBlur = status === "playing" ? 50 : 110;
  ctx.fillStyle = "#14171f";
  ctx.beginPath();
  ctx.roundRect(x - 14, y - 62, w + 28, h + 76, 20);
  ctx.fill();
  ctx.shadowColor = "transparent";
  ctx.strokeStyle = status === "won" ? COLOR.win : status === "lost" ? COLOR.fail : COLOR.hot;
  ctx.lineWidth = 6;
  ctx.stroke();
  ctx.fillStyle = COLOR.paper;
  ctx.font = display(36);
  ctx.fillText("WHAT CLAUDE OPUS 5.6 SEES", x + 6, y - 16);

  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.fillStyle = "rgb(32,34,40)";
  ctx.fillRect(0, 0, 768, 864);
  const gap = n && n < WIN ? TIMES[n + 1] - TIMES[n] : 0.16;
  const state = n ? between(n, ramp(t, TIMES[n], TIMES[n] + Math.min(0.15, gap))) : run.initial_state;
  env.drawState(ctx, state, env.sprites, { tile: TILE, frame: Math.floor(t * 5) });
  button(ctx, [16, 784, 176, 848], "Undo", "rgb(225,225,230)", "#000");
  button(ctx, [192, 784, 352, 848], "Restart", "rgb(225,225,230)", "#000");
  if (status === "won") button(ctx, [368, 784, 752, 848], "YOU WIN!", "rgb(30,140,60)", "#fff");
  if (status === "lost") button(ctx, [368, 784, 752, 848], "YOU LOST", "rgb(190,40,40)", "#fff");

  const point = (i) => run.steps[clamp(i, 1, WIN) - 1].action.args.click;
  ctx.lineCap = "round";
  for (let i = Math.max(2, n - 7); i <= n; i++) {
    const fade = 1 - (t - TIMES[i]) / 0.3;
    if (fade <= 0) continue;
    ctx.globalAlpha = fade * 0.8;
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 12 * fade;
    ctx.beginPath();
    ctx.moveTo(...point(i - 1));
    ctx.lineTo(...point(i));
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  for (let i = Math.max(1, n - 9); i <= n; i++) ripple(ctx, (t - TIMES[i]) * (i > 3 ? 1.9 : 1), ...point(i), i > 3 ? 60 : 110);

  const from = n ? point(n) : [620, 700];
  const to = point(n + 1);
  const start = n ? TIMES[n] + Math.min(0.08, gap * 0.3) : at(1);
  const glide = n >= WIN ? 1 : inOut(ramp(t, start, TIMES[n + 1] - Math.min(0.05, gap * 0.2)));
  const press = n ? 1 - ramp(t, TIMES[n], TIMES[n] + 0.12) : 0;
  if (t < at(6.3)) cursor(ctx, lerp(from[0], to[0], glide), lerp(from[1], to[1], glide), press);
  ctx.restore();
}

function thought(ctx, t, { from, to, size, lines }) {
  if (t < from || t >= to) return;
  const pop = outBack(ramp(t, from, from + 0.18));
  ctx.save();
  ctx.translate(96, 740);
  ctx.scale(pop, pop);
  ctx.fillStyle = COLOR.paper;
  ctx.beginPath();
  ctx.roundRect(0, lines.length > 1 ? -100 : -56, 760, lines.length > 1 ? 212 : 124, 30);
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(755, -20);
  ctx.lineTo(812, 6);
  ctx.lineTo(755, 32);
  ctx.fill();
  ctx.fillStyle = COLOR.ink;
  ctx.font = `700 ${size}px "${FONT.body}"`;
  lines.forEach((line, i) => ctx.fillText(line, 40, (lines.length > 1 ? -14 : 28) + i * 78));
  ctx.restore();
}

export default {
  id: "play",
  async load(env) {
    run = await env.replay("play_visual/opus");
  },
  draw(ctx, t, env) {
    const n = TIMES.findLastIndex((time, i) => i > 0 && t >= time - 1e-6);
    const clicks = Math.max(0, n);
    const won = t - at(6);
    backdrop(ctx, t, 1366, 540, won >= 0 ? COLOR.win : COLOR.grass, 0.35 + ramp(t, 1.4, 2.8) * 0.65);
    ctx.save();
    shake(ctx, won, 26);
    shake(ctx, t - TIMES[LOST], 14, 0.25);
    shake(ctx, t - 0.2, 14, 0.25);
    const punch = 1 + 0.05 * (1 - ramp(won, 0, 0.3)) * (won >= 0 ? 1 : 0) + 0.02 * ramp(t, 1, 2.8);
    ctx.translate(1366, 560);
    ctx.scale(punch, punch);
    ctx.translate(-1366, -560);
    gameWindow(ctx, t, clicks, env);
    ctx.restore();
    vignette(ctx, 0.5);

    const veil = 1 - ramp(t, 0.7, 0.95);
    ctx.fillStyle = `rgba(11,13,18,${0.5 * veil})`;
    ctx.fillRect(0, 0, 1920, 1080);

    if (won < 0) {
      slam(ctx, t, [["NOBODY", COLOR.paper]], 96, 330, 124, 1.0);
      slam(ctx, t, [["TOLD IT", COLOR.paper]], 96, 455, 124, 1.08);
      slam(ctx, t, [["THE RULES", COLOR.gold]], 96, 580, 124, 1.16);
      THOUGHTS.forEach((entry) => thought(ctx, t, entry));
      if (clicks) type(ctx, [["CLICK ", COLOR.paper], [String(clicks), COLOR.hot]], 96, 985, 96);
    } else {
      slam(ctx, t, [["WON IN", COLOR.paper]], 96, 400, 170, at(6));
      slam(ctx, t, [["41", COLOR.win]], 84, 730, 400, at(6) + 0.08);
      slam(ctx, t, [["CLICKS", COLOR.paper]], 96, 910, 170, at(6) + 0.16);
      const spot = [SCREEN.x + 432 * SCREEN.scale, SCREEN.y + 432 * SCREEN.scale];
      burst(ctx, won, ...spot, { count: 90, reach: 1000, size: 30, life: 1.1 });
      ctx.fillStyle = `rgba(255,255,255,${0.75 * (1 - ramp(won, 0, 0.16))})`;
      ctx.fillRect(0, 0, 1920, 1080);
    }
    title(ctx, t, 1, "PLAY IT");
  },
};
