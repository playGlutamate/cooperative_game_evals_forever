import { drawSheep } from "../lib/actors.js";
import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { cursor, ripple } from "../lib/cursor.js";
import { inOut, lerp, out, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { backdrop, card, fade, measure, quote, say } from "../lib/type.js";
import { BEAT, SCENES } from "../timeline.js";

const { start: START, duration: LENGTH } = SCENES.find((scene) => scene.id === "play");
const SCREEN = { x: 1040, y: 100, scale: 1.02 };
const TILE = 96;
const PEN = [4, 4];
const LEFT = 96;
const LOST = 17;
const RESTART = 18;
const WIN = 41;

const OPEN = 1.08;
const PLAN = 1.4;
const LOSS = 6.5 * BEAT;
const RETHINK = LOSS + 0.12;
const SWAP = [RETHINK + 0.35, RETHINK + 0.85];
const WON = 10 * BEAT;
// [input number, time]. Inputs between two marks are spread evenly.
const MARKS = [[1, 1.16], [9, PLAN], [10, 1.85], [LOST, LOSS], [RESTART, SWAP[1] - 0.1], [WIN, WON]];
const TIMES = Array.from({ length: WIN + 1 }, (_, i) => {
  if (i < 2) return MARKS[0][1];
  const next = MARKS.findIndex(([n]) => n >= i);
  const [[n0, t0], [n1, t1]] = [MARKS[next - 1], MARKS[next]];
  return lerp(t0, t1, (i - n0) / (n1 - n0));
});
const ringed = (n) => [10, LOST, RESTART, WIN].includes(n);

// Both are messages in transcript.jsonl: the first comes between inputs 9 and 10, the second between 17 and 18.
const FIRST = { label: "Opus 5.6's plan after 9 inputs", text: "I'll undo and deliver them in order: 1, then 2, then 3." };
const SECOND = { label: "Opus 5.6's reasoning after 17 inputs", text: "Putting sheep 1 in first loses the game... I'll try 3, 2, 1." };

let run;
/** When each sheep goes into the pen on the last try: { 3: time, 2: time, 1: time }. */
let delivered;

/** The state while input `n` plays out: `k` runs 0 to 1. Undo and restart glide back too. */
function between(n, k) {
  const before = n > 1 ? run.steps[n - 2].state : run.initial_state;
  const { state, action } = run.steps[n - 1];
  if (k >= 1) return state;
  const step = out(k);
  const back = action.name === "undo" || action.name === "restart";
  const [from, to] = back ? [state.sheep, before.sheep] : [before.sheep, state.sheep];
  const sheep = from.map(([x, y, value]) => {
    const [tx, ty] = to.find((s) => s[2] === value) ?? (back ? [x, y] : PEN);
    const move = back ? 1 - step : step;
    return [lerp(x, tx, move), lerp(y, ty, move), value];
  });
  const [px, py] = before.players[0];
  const [qx, qy] = state.players[0];
  return { ...state, sheep, players: [[lerp(px, qx, step), lerp(py, qy, step)]] };
}

function button(ctx, [left, top, right, bottom], text, fill, ink) {
  ctx.fillStyle = fill;
  ctx.fillRect(left, top, right - left, bottom - top);
  ctx.fillStyle = ink;
  ctx.font = `600 32px "${FONT.body}"`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, (left + right) / 2, (top + bottom) / 2 + 2);
}

/** The screen Opus clicks on, live from start to end. */
function screen(ctx, t, n, env) {
  const { x, y, scale } = SCREEN;
  const status = n ? run.steps[n - 1].state.status : "playing";
  card(ctx, x, y, 768 * scale, 864 * scale, () => {
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.fillStyle = "rgb(32,34,40)";
    ctx.fillRect(0, 0, 768, 864);
    const gap = n && n < WIN ? TIMES[n + 1] - TIMES[n] : 0.2;
    const length = n === RESTART ? 0.04 : Math.min(0.2, gap);
    const state = n ? between(n, ramp(t, TIMES[n], TIMES[n] + length)) : run.initial_state;
    env.drawState(ctx, state, env.sprites, { tile: TILE, frame: Math.floor(t * 4) });
    outlinePen(ctx, PEN[0] * TILE, PEN[1] * TILE, TILE);
    button(ctx, [16, 784, 176, 848], "Undo", "rgb(225,225,230)", "#000");
    button(ctx, [192, 784, 352, 848], "Restart", "rgb(225,225,230)", "#000");
    if (status === "won") button(ctx, [368, 784, 752, 848], "YOU WIN!", "rgb(30,140,60)", "#fff");
    if (status === "lost") button(ctx, [368, 784, 752, 848], "YOU LOST", "rgb(190,40,40)", "#fff");

    const point = (i) => run.steps[i - 1].action.args.click;
    for (let i = Math.max(1, n - 8); i <= n; i++) if (ringed(i)) ripple(ctx, t - TIMES[i], ...point(i), 60);
    const from = n ? point(n) : [420, 640];
    const to = point(Math.min(WIN, n + 1));
    const begin = n ? TIMES[n] + gap * 0.2 : OPEN;
    const glide = n >= WIN ? 0 : inOut(ramp(t, begin, TIMES[n + 1] - gap * 0.1));
    const press = n ? 1 - ramp(t, TIMES[n], TIMES[n] + 0.12) : 0;
    ctx.globalAlpha *= 1 - ramp(t, WON + 0.2, WON + 0.45);
    cursor(ctx, lerp(from[0], to[0], glide), lerp(from[1], to[1], glide), press, 76);
  });
}

function badge(ctx, k, x, y, good) {
  if (k <= 0) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(lerp(0.6, 1, out(k)), lerp(0.6, 1, out(k)));
  ctx.globalAlpha *= k;
  ctx.fillStyle = good ? COLOR.win : COLOR.fail;
  ctx.beginPath();
  ctx.arc(0, 0, 25, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 6;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.beginPath();
  for (const line of good ? [[[-10, 1], [-3, 8], [11, -8]]] : [[[-8, -8], [8, 8]], [[8, -8], [-8, 8]]]) {
    line.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)));
  }
  ctx.stroke();
  ctx.restore();
}

/** The order it means to deliver them in: 1 2 3, then 3 2 1 once the game has said no. */
function order(ctx, t, env) {
  const [y, size, gap] = [715, 168, 200];
  const swap = inOut(ramp(t, ...SWAP));
  say(ctx, t - PLAN - 0.35, ["Its plan"], { x: LEFT + 8, y: 590, size: 40, align: "left", color: COLOR.quiet });
  [1, 2, 3].forEach((value, i) => {
    const show = ramp(t, PLAN + 0.45 + i * 0.12, PLAN + 0.75 + i * 0.12);
    if (show <= 0) return;
    const x = LEFT + 90 + lerp(i, 2 - i, swap) * gap;
    const lift = Math.sin(swap * Math.PI) * (value === 1 ? -60 : value === 3 ? 60 : 0);
    ctx.save();
    ctx.globalAlpha *= show;
    drawSheep(ctx, env.sprites, x, y + lift + 20 * (1 - out(show)), size, { value, shadow: 0.14, frame: Math.floor(t * 4) });
    if (value === 1) badge(ctx, ramp(t, LOSS, LOSS + 0.2) * (1 - ramp(t, SWAP[0] - 0.1, SWAP[0] + 0.1)), x + 62, y - 62, false);
    badge(ctx, ramp(t, delivered[value], delivered[value] + 0.2), x + 62, y - 62, true);
    ctx.restore();
  });
}

function words(ctx, t, { label, text }, start, end = Infinity) {
  if (t < start || t > end) return;
  ctx.save();
  ctx.globalAlpha *= 1 - ramp(t, end - 0.12, end);
  quote(ctx, t - start, { x: LEFT, y: 205, width: 860, label, text, size: 50 });
  ctx.restore();
}

export default {
  id: "play",
  async load(env) {
    run = await env.replay("play_visual/opus");
    delivered = Object.fromEntries([3, 2, 1].map((value) => {
      const step = run.steps.findIndex(({ state }, i) => i + 1 > RESTART && !state.sheep.some((s) => s[2] === value));
      return [value, TIMES[step + 1]];
    }));
  },
  draw(ctx, t, env) {
    backdrop(ctx, START + t);
    fade(ctx, 1 - ramp(t, LENGTH - 0.12, LENGTH), (layer) => picture(layer, t, env));
  },
};

function picture(ctx, t, env) {
  const n = Math.max(0, TIMES.findLastIndex((time, i) => i > 0 && t >= time - 1e-6));
  if (t > OPEN) {
    fade(ctx, ramp(t, OPEN, OPEN + 0.25), (layer) => {
      layer.translate(0, 40 * (1 - out(ramp(t, OPEN, OPEN + 0.5))));
      screen(layer, t, n, env);
    });
  }
  words(ctx, t, FIRST, PLAN, RETHINK);
  words(ctx, t, SECOND, RETHINK);
  order(ctx, t, env);
  if (n && t < WON) say(ctx, t - PLAN + 1, [`Input ${n}`], { x: LEFT + 4, y: 955, size: 88, align: "left" });
  const note = `Solved in ${WIN} inputs`;
  stamp(ctx, t - WON, { x: LEFT + (measure(ctx, note, 46) + 150) / 2, y: 925, passed: true, note });
  chapter(ctx, t, 1, "Blind playtesting with no rules");
}
