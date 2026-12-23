import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { inOut, lerp, out, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { alpha, bubble, lookHere, moveAt, tween, type } from "../lib/versus.js";
import { BEAT } from "../timeline.js";

const beat = (n) => n * BEAT;
const MOVE_TIMES = [3, 3.5, 3.75, 4, 4.25, 4.5, 4.75, 5, 5.25, 5.5, 5.75, 6, 6.3, 6.6, 6.85, 7.1, 7.5, 8.5].map(beat);
const [THIRD, LAST] = MOVE_TIMES.slice(16);
const RESULT = beat(9);
const SORRY = beat(9.95);
const CAPTION_OUT = beat(3.9);
const TILE = 124;
// The walkable part of the level. The rest is water and wall.
const CROP = { x: 1, y: 1, columns: 6, rows: 5 };
const WIDTH = CROP.columns * TILE;
const HEIGHT = CROP.rows * TILE;
const TOP = 236;
const SIDES = { haiku: 58, opus: 1862 - WIDTH };
const PEN = [4, 4];

// Each quote is cut from the message sent with that move. load() checks it against the replay.
const CHECKED = { move: 2, from: CAPTION_OUT, to: beat(7), text: "I checked P1's plan step by step: it works, no errors." };
const REGRET = { move: 17, from: SORRY, to: Infinity, text: "Sorry team...", size: 84 };

let runs;

function check(run, { move, text }) {
  const said = run.steps[move - 1].message;
  if (!said.includes(text.replaceAll("...", ""))) throw new Error(`move ${move} never said: ${text}`);
}

const place = (left, x, y) => [left + (x - CROP.x + 0.5) * TILE, TOP + (y - CROP.y + 0.5) * TILE];

function sheepIcon(ctx, env, x, y, value, since) {
  const size = 76;
  const lit = since >= 0;
  const pop = lit ? 0.5 * (1 - out(ramp(since, 0, 0.35))) : 0;
  ctx.save();
  ctx.translate(x + size / 2, y + size / 2);
  ctx.scale(1 + pop, 1 + pop);
  ctx.globalAlpha *= lit ? 1 : 0.35;
  ctx.fillStyle = lit ? COLOR.win : "#59606f";
  ctx.beginPath();
  ctx.roundRect(-size / 2, -size / 2, size, size, 14);
  ctx.fill();
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(env.sprites.sheep, 0, 0, 128, 128, -size / 2, -size / 2, size, size);
  const cell = 2 * value - 1;
  ctx.drawImage(env.sprites.digits, (cell % 4) * 128, Math.floor(cell / 4) * 128, 128, 128, -size / 2, -size / 2, size, size);
  ctx.restore();
}

function counter(ctx, t, n) {
  const left = 18 - n;
  const kick = n ? 1 - out(ramp(t - MOVE_TIMES[n - 1], 0, 0.2)) : 0;
  const color = left <= 5 ? COLOR.fail : left <= 9 ? COLOR.gold : COLOR.paper;
  type(ctx, "MOVES", 960, 392, 62, { align: "center" });
  type(ctx, "LEFT", 960, 456, 62, { align: "center" });
  ctx.save();
  ctx.translate(960, 594);
  ctx.scale(1 + 0.16 * kick, 1 + 0.16 * kick);
  type(ctx, String(left), 0, 88, left > 9 ? 218 : 240, { align: "center", color });
  ctx.restore();
}

function side(ctx, t, env, { run, name, left, passed }) {
  const { n, k } = moveAt(t, MOVE_TIMES, t >= LAST ? 0.3 : 0.2);
  const state = tween(run, n, k);

  type(ctx, name, left, 212, 58);
  for (const value of [3, 2, 1]) {
    const at = MOVE_TIMES[run.steps.findIndex((s) => s.state.penned.includes(value))];
    sheepIcon(ctx, env, left + WIDTH - value * 88 + 12, 150, value, at === undefined ? -1 : t - at - 0.12);
  }

  ctx.fillStyle = t < RESULT ? COLOR.paper : passed ? COLOR.win : COLOR.fail;
  ctx.fillRect(left - 6, TOP - 6, WIDTH + 12, HEIGHT + 12);
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, TOP, WIDTH, HEIGHT);
  ctx.clip();
  ctx.translate(left - CROP.x * TILE, TOP - CROP.y * TILE);
  const frame = Math.floor(t * 7);
  env.drawState(ctx, { ...state, sheep: [], players: [] }, env.sprites, { tile: TILE, frame });
  outlinePen(ctx, PEN[0] * TILE, PEN[1] * TILE, TILE);
  // An empty grid paints no ground, so this only adds the moving pieces.
  env.drawState(ctx, { ...state, grid: [""] }, env.sprites, { tile: TILE, frame });
  if (n && t < RESULT) {
    const { player } = run.steps[n - 1].action;
    const [x, y] = state.players[player];
    ctx.strokeStyle = COLOR.players[player];
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.roundRect(x * TILE + 4, y * TILE + 4, TILE - 8, TILE - 8, 18);
    ctx.stroke();
  }
  ctx.restore();
  return state;
}

function say(ctx, t, run, state, quote, { left, y, width }) {
  if (t < quote.from || t >= quote.to) return;
  const { player } = run.steps[quote.move - 1].action;
  const [px, py] = place(left, ...state.players[player]);
  const enter = ramp(t, quote.from, quote.from + 0.16);
  bubble(ctx, { text: quote.text, size: quote.size, player, x: Math.min(left, 1862 - width), y, width, target: [px, py + TILE * 0.42], enter });
}

export default {
  id: "multiplayer",
  hits: [[THIRD + 0.12, 0.35], [RESULT, 0.6]],
  calm: [[beat(2), beat(7)], [SORRY - 0.05, beat(12)]],
  async load(env) {
    const [haiku, opus] = await Promise.all([env.replay("multi_agent_4p/haiku"), env.replay("multi_agent_4p/opus")]);
    check(opus, CHECKED);
    check(haiku, REGRET);
    runs = { haiku, opus };
  },
  draw(ctx, t, env) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
    const { n } = moveAt(t, MOVE_TIMES);
    const opus = side(ctx, t, env, { run: runs.opus, name: "OPUS 5.6", left: SIDES.opus, passed: true });
    const haiku = side(ctx, t, env, { run: runs.haiku, name: "HAIKU 5.5", left: SIDES.haiku, passed: false });
    counter(ctx, t, n);

    lookHere(ctx, ...place(SIDES.opus, ...PEN), ramp(t, THIRD, THIRD + 0.4), { color: COLOR.win, radius: 84 });
    lookHere(ctx, ...place(SIDES.haiku, 3, 4), ramp(t, THIRD + 0.3, LAST + 0.1), { color: COLOR.fail, radius: 84 });
    say(ctx, t, runs.opus, opus, CHECKED, { left: SIDES.opus, y: 880, width: 1010 });

    const middle = (left) => left + WIDTH / 2;
    stamp(ctx, t - RESULT, { x: middle(SIDES.opus), y: 400, passed: true, note: "3/3 SHEEP" });
    const quiet = inOut(ramp(t, SORRY - 0.12, SORRY + 0.12));
    if (quiet > 0) {
      ctx.fillStyle = alpha(COLOR.ink, 0.5 * quiet);
      ctx.fillRect(SIDES.haiku + WIDTH + 6, 0, 1920, 1080);
    }
    stamp(ctx, t - RESULT, { x: middle(SIDES.haiku), y: 400, passed: false, note: "2/3 SHEEP" });
    say(ctx, t, runs.haiku, haiku, REGRET, { left: SIDES.haiku, y: 880, width: WIDTH });

    // The boards wait until the title has passed over them on its way to the corner.
    ctx.fillStyle = alpha(COLOR.ink, 1 - ramp(t, 0.7, 0.8));
    ctx.fillRect(0, 0, 1920, 1080);

    const caption = ramp(t, 0.68, 0.84) * (1 - ramp(t, CAPTION_OUT - 0.1, CAPTION_OUT));
    if (caption > 0) {
      ctx.save();
      ctx.globalAlpha = caption;
      type(ctx, "4 AGENTS. 18 MOVES.", 960, lerp(1000, 966, out(ramp(t, 0.68, 0.9))), 100, { align: "center" });
      ctx.restore();
    }
    type(ctx, "Real replays. One attempt per model.", 1862, 108, 36, { align: "right", font: FONT.body, weight: 700, color: alpha(COLOR.paper, 0.85) });
    chapter(ctx, t, 3, "TEAM UP");
  },
};
