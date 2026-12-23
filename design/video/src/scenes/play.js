import { drawSheep } from "../lib/actors.js";
import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { arrive, backdrop, caption, cursor, ripple } from "../lib/cursor.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BEAT } from "../timeline.js";

const SCREEN = { x: 960, y: 96, scale: 1.075 };
const TILE = 96;
const PEN = [4, 4];
const LOST = 17;
const RESTART = 18;
const WIN = 41;
const at = (beat) => beat * BEAT;

const PLAN = 0.8;
const LOSS = at(5);
const RETHINK = LOSS + 0.12;
const SWAP = [RETHINK + 0.45, RETHINK + 0.9];
const WON = at(9);
// [input number, time]. Inputs between two marks are spread evenly.
const MARKS = [[1, 0.82], [9, 1], [10, 1.3], [LOST, LOSS], [RESTART, SWAP[1]], [WIN - 1, WON - 0.1], [WIN, WON]];
const TIMES = Array.from({ length: WIN + 1 }, (_, i) => {
  if (i < 2) return MARKS[0][1];
  const next = MARKS.findIndex(([n]) => n >= i);
  const [[n0, t0], [n1, t1]] = [MARKS[next - 1], MARKS[next]];
  return lerp(t0, t1, (i - n0) / (n1 - n0));
});
const ringed = (n) => [10, LOST, RESTART, WIN].includes(n);
// Messages the model wrote, in transcript.jsonl: the first between inputs 9 and 10, the second between 17 and 18.
const FIRST = { when: "plan after 9 inputs", lines: ["\u201c...deliver them in order:", "1, then 2, then 3.\u201d"] };
const SECOND = { when: "reasoning after 17 inputs", lines: ["\u201cPutting sheep 1 in first", "loses the game...", "I'll try 3, 2, 1.\u201d"] };

let run;
/** When each sheep goes into the pen on the last try: { 3: time, 2: time, 1: time }. */
let delivered;

/** The state while click `n` plays out: `k` runs 0 to 1. Undo and restart jump. */
function between(n, k) {
  const before = n > 1 ? run.steps[n - 2].state : run.initial_state;
  const { state, action } = run.steps[n - 1];
  if (k >= 1 || action.name === "undo" || action.name === "restart") return state;
  const step = out(k);
  const [px, py] = before.players[0];
  const [qx, qy] = state.players[0];
  const sheep = before.sheep.map(([x, y, value]) => {
    const [tx, ty] = state.sheep.find((s) => s[2] === value) ?? PEN;
    return [lerp(x, tx, step), lerp(y, ty, step), value];
  });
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

function gameWindow(ctx, t, n, env) {
  const { x, y, scale } = SCREEN;
  const status = n ? run.steps[n - 1].state.status : "playing";
  const edge = { won: COLOR.win, lost: COLOR.fail, playing: "#39415a" }[status];
  ctx.save();
  ctx.translate(lerp(160, 0, out(ramp(t, 0.45, 0.75))), 0);
  ctx.fillStyle = "#14171f";
  ctx.strokeStyle = edge;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.roundRect(x - 14, y - 66, 768 * scale + 28, 864 * scale + 80, 18);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = COLOR.paper;
  ctx.font = `600 38px "${FONT.display}"`;
  ctx.fillText("What Claude Opus 5.6 sees", x + 4, y - 17);

  ctx.translate(x, y);
  ctx.scale(scale, scale);
  ctx.fillStyle = "rgb(32,34,40)";
  ctx.fillRect(0, 0, 768, 864);
  const gap = n && n < WIN ? TIMES[n + 1] - TIMES[n] : 0.16;
  const state = n ? between(n, ramp(t, TIMES[n], TIMES[n] + Math.min(0.15, gap))) : run.initial_state;
  env.drawState(ctx, state, env.sprites, { tile: TILE, frame: status === "lost" ? 0 : Math.floor(t * 5) });
  outlinePen(ctx, PEN[0] * TILE, PEN[1] * TILE, TILE);
  button(ctx, [16, 784, 176, 848], "Undo", "rgb(225,225,230)", "#000");
  button(ctx, [192, 784, 352, 848], "Restart", "rgb(225,225,230)", "#000");
  if (status === "won") button(ctx, [368, 784, 752, 848], "YOU WIN!", "rgb(30,140,60)", "#fff");
  if (status === "lost") button(ctx, [368, 784, 752, 848], "YOU LOST", "rgb(190,40,40)", "#fff");

  const point = (i) => run.steps[i - 1].action.args.click;
  for (let i = Math.max(1, n - 1); i <= n; i++) if (ringed(i)) ripple(ctx, t - TIMES[i], ...point(i));
  const from = n ? point(n) : [620, 700];
  const to = point(Math.min(WIN, n + 1));
  const start = n ? TIMES[n] + Math.min(0.08, gap * 0.3) : 0.6;
  const glide = n >= WIN || status === "lost" ? 0 : inOut(ramp(t, start, TIMES[n + 1] - Math.min(0.04, gap * 0.2)));
  const press = n ? 1 - ramp(t, TIMES[n], TIMES[n] + 0.12) : 0;
  if (t < WON + 0.15 && status !== "lost") cursor(ctx, lerp(from[0], to[0], glide), lerp(from[1], to[1], glide), press);
  ctx.restore();
}

/** The model's words, with who said them and when. */
function words(ctx, t, { when, lines }, start) {
  ctx.save();
  arrive(ctx, t, start);
  caption(ctx, [["Opus 5.6's ", COLOR.gold], [when, COLOR.gold]], 96, 250, 44);
  lines.forEach((line, i) => caption(ctx, [[line, COLOR.paper]], 96 + (i ? 22 : 0), 345 + i * 84, 66));
  ctx.restore();
}

function badge(ctx, k, x, y, good) {
  if (k <= 0) return;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(outBack(k), outBack(k));
  ctx.fillStyle = good ? COLOR.win : COLOR.fail;
  ctx.beginPath();
  ctx.arc(0, 0, 32, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = COLOR.ink;
  ctx.lineWidth = 8;
  ctx.lineCap = ctx.lineJoin = "round";
  ctx.beginPath();
  for (const line of good ? [[[-13, 1], [-4, 10], [14, -10]]] : [[[-10, -10], [10, 10]], [[10, -10], [-10, 10]]]) {
    line.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)));
  }
  ctx.stroke();
  ctx.restore();
}

/** The order it means to deliver them in: 1 2 3, then 3 2 1 once the game has said no. */
function order(ctx, t, env) {
  const swap = inOut(ramp(t, ...SWAP));
  [1, 2, 3].forEach((value, i) => {
    const show = ramp(t, PLAN + 0.15 + i * 0.1, PLAN + 0.4 + i * 0.1);
    if (show <= 0) return;
    const x = 200 + lerp(i, 2 - i, swap) * 250;
    const y = 690 + Math.sin(swap * Math.PI) * (value === 1 ? -70 : value === 3 ? 70 : 0);
    ctx.save();
    ctx.globalAlpha *= show;
    drawSheep(ctx, env.sprites, x, y + 24 * (1 - out(show)), 210, { value, frame: Math.floor(t * 5) });
    if (value === 1) badge(ctx, ramp(t, LOSS, LOSS + 0.16) * (1 - ramp(t, SWAP[0], SWAP[0] + 0.15)), x + 78, y - 78, false);
    badge(ctx, ramp(t, delivered[value], delivered[value] + 0.16), x + 78, y - 78, true);
    ctx.restore();
  });
}

export default {
  id: "play",
  hits: [[WON, 0.4]],
  async load(env) {
    run = await env.replay("play_visual/opus");
    delivered = Object.fromEntries([3, 2, 1].map((value) => {
      const step = run.steps.findIndex(({ state }, i) => i + 1 > RESTART && !state.sheep.some((s) => s[2] === value));
      return [value, TIMES[step + 1]];
    }));
  },
  draw(ctx, t, env) {
    const n = Math.max(0, TIMES.findLastIndex((time, i) => i > 0 && t >= time - 1e-6));
    backdrop(ctx, 1370, 540);
    gameWindow(ctx, t, n, env);
    if (t < RETHINK) words(ctx, t, FIRST, PLAN);
    else words(ctx, t, SECOND, RETHINK);
    order(ctx, t, env);
    if (n && t < WON) caption(ctx, [["Input ", COLOR.paper], [String(n), COLOR.hot]], 96, 975, 96);
    stamp(ctx, t - WON, { x: 450, y: 920, passed: true, note: "Solved in 41 inputs", scale: 0.95 });
    chapter(ctx, t, 1, "Blind playtesting with no rules");
  },
};
