import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { arrive, backdrop, caption, cursor, ripple } from "../lib/cursor.js";
import { inOut, lerp, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BEAT } from "../timeline.js";

const SCREEN = { x: 960, y: 96, scale: 1.075 };
const TILE = 96;
const PEN = [4, 4];
const LOST = 17;
const WIN = 41;
const at = (beat) => beat * BEAT;

const LOSS = at(3.25);
const THINK = LOSS + 0.49;
const RETRY = THINK + 1.21;
const WON = at(7.75);
// [click number, time]. Clicks between two marks are spread evenly.
const MARKS = [[1, 0.82], [2, 1.16], [LOST, LOSS], [18, RETRY + 0.03], [19, RETRY + 0.12], [WIN - 1, WON - 0.13], [WIN, WON]];
const TIMES = Array.from({ length: WIN + 1 }, (_, i) => {
  if (i < 2) return MARKS[0][1];
  const next = MARKS.findIndex(([n]) => n >= i);
  const [[n0, t0], [n1, t1]] = [MARKS[next - 1], MARKS[next]];
  return lerp(t0, t1, (i - n0) / (n1 - n0));
});
const ringed = (n) => n <= 2 || n >= WIN - 1;
// Said between click 17 and click 18 in transcript.jsonl.
const QUOTE = ["\u201cPutting sheep 1 in first", "loses the game...", "I'll try 3, 2, 1.\u201d"];

// From the playtest note in its final message.
const NOTE = ["\u201c\u2018Put # here\u2019 doesn't", "mention order\u201d"];

let run;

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
  ctx.font = `700 32px "${FONT.body}"`;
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
  ctx.font = `40px "${FONT.display}"`;
  ctx.fillText("WHAT CLAUDE OPUS 5.6 SEES", x + 4, y - 17);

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

/** The game's own verdict, big enough to read, in the look of the result stamps. */
function lost(ctx, age) {
  if (age < 0) return;
  const zoom = lerp(1.5, 1, outBack(ramp(age, 0, 0.14)));
  ctx.save();
  ctx.translate(SCREEN.x + 384 * SCREEN.scale, 330);
  ctx.rotate(0.06);
  ctx.scale(zoom, zoom);
  ctx.beginPath();
  ctx.roundRect(-400, -105, 800, 210, 22);
  ctx.fillStyle = "rgba(11,13,18,.94)";
  ctx.fill();
  ctx.lineWidth = 14;
  ctx.strokeStyle = ctx.fillStyle = COLOR.fail;
  ctx.stroke();
  ctx.font = `128px "${FONT.display}"`;
  ctx.textAlign = "center";
  ctx.fillText("YOU LOST", 0, 46);
  ctx.restore();
}

function thought(ctx) {
  ctx.fillStyle = COLOR.ink;
  ctx.fillRect(0, 0, 1920, 1080);
  ctx.fillStyle = COLOR.paper;
  ctx.font = `700 124px "${FONT.body}"`;
  QUOTE.forEach((line, i) => ctx.fillText(line, 170 + (i ? 58 : 0), 400 + i * 165));
  caption(ctx, [["CLAUDE OPUS 5.6", COLOR.gold], [", AFTER CLICK 17", COLOR.paper]], 232, 900, 46);
}

/** What the designer gets out of it. */
function playtestNote(ctx) {
  ctx.save();
  caption(ctx, [["ITS PLAYTEST NOTE", COLOR.gold]], 96, 700, 46);
  ctx.fillStyle = COLOR.paper;
  ctx.font = `700 76px "${FONT.body}"`;
  NOTE.forEach((line, i) => ctx.fillText(line, 96 + (i ? 32 : 0), 800 + i * 92));
  ctx.restore();
}

export default {
  id: "play",
  hits: [[LOSS, 0.5], [WON, 0.4]],
  calm: [[LOSS + 0.1, RETRY - 0.01]],
  async load(env) {
    run = await env.replay("play_visual/opus");
  },
  draw(ctx, t, env) {
    if (t >= THINK && t < RETRY) {
      thought(ctx);
    } else {
      const n = Math.max(0, TIMES.findLastIndex((time, i) => i > 0 && t >= time - 1e-6));
      backdrop(ctx, 1370, 540);
      gameWindow(ctx, t, n, env);
      if (t < THINK) {
        ctx.save();
        arrive(ctx, t, 0.7);
        caption(ctx, [["NOBODY", COLOR.paper]], 96, 420, 124);
        caption(ctx, [["TOLD IT", COLOR.paper]], 96, 550, 124);
        caption(ctx, [["THE RULES", COLOR.gold]], 96, 680, 124);
        ctx.restore();
        lost(ctx, t - LOSS);
      }
      if (n && n < WIN) caption(ctx, [["CLICK ", COLOR.paper], [String(n), COLOR.hot]], 96, 975, 96);
      stamp(ctx, t - WON, { x: 500, y: 390, passed: true, note: "ONLY TOOK 41 CLICKS", scale: 1.15 });
      if (t >= WON) playtestNote(ctx);
    }
    chapter(ctx, t, 1, "PLAY IT");
  },
};
