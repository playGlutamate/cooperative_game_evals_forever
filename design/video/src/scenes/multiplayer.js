import { chapter, outlinePen, stamp } from "../lib/chapter.js";
import { inOut, out, ramp } from "../lib/ease.js";
import { COLOR } from "../lib/theme.js";
import { backdrop, card, fade, quote, say } from "../lib/type.js";
import { lookHere, moveAt, tween } from "../lib/versus.js";
import { BEAT, SCENES } from "../timeline.js";

const START = SCENES.find((s) => s.id === "multiplayer").start;
const beat = (n) => n * BEAT;
const MOVE_TIMES = [3, 3.4, 3.7, 4, 4.25, 4.5, 4.75, 5, 5.25, 5.5, 5.75, 6, 6.3, 6.6, 6.85, 7.1, 7.5, 8.5].map(beat);
const [THIRD, LAST] = MOVE_TIMES.slice(16);
const RESULT = beat(9);
const SORRY = beat(9.95);
const TILE = 110;
// The walkable part of the level. The rest is water and wall.
const CROP = { x: 1, y: 1, columns: 6, rows: 5 };
const WIDTH = CROP.columns * TILE;
const HEIGHT = CROP.rows * TILE;
const TOP = 256;
const ENTER = 1.08;
const SIDES = { haiku: 96, opus: 1824 - WIDTH };
const PEN = [4, 4];

// Each quote is cut from the message sent with that move. load() checks it against the replay.
const CHECKED = { move: 2, from: MOVE_TIMES[1], to: beat(7.9), text: "I checked P1's plan step by step: it works..." };
const REGRET = { move: 17, from: SORRY, to: Infinity, text: "Sorry team..." };

let runs;

function check(run, { move, text }) {
  const said = run.steps[move - 1].message;
  if (!said.includes(text.replaceAll("...", ""))) throw new Error(`move ${move} never said: ${text}`);
}

const place = (left, x, y) => [left + (x - CROP.x + 0.5) * TILE, TOP + (y - CROP.y + 0.5) * TILE];

/** One of the three sheep above a board. It turns green when its sheep is in the pen. */
function sheepIcon(ctx, env, x, y, value, since) {
  const size = 60;
  const lit = out(ramp(since, 0, 0.35));
  ctx.save();
  ctx.fillStyle = COLOR.bubble;
  ctx.beginPath();
  ctx.roundRect(x, y, size, size, 14);
  ctx.fill();
  ctx.save();
  ctx.globalAlpha *= lit;
  ctx.fillStyle = COLOR.win;
  ctx.fill();
  ctx.restore();
  ctx.globalAlpha *= 0.35 + 0.65 * lit;
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(env.sprites.sheep, 0, 0, 128, 128, x, y, size, size);
  const cell = 2 * value - 1;
  ctx.drawImage(env.sprites.digits, (cell % 4) * 128, Math.floor(cell / 4) * 128, 128, 128, x, y, size, size);
  ctx.restore();
}

function side(ctx, t, env, { run, name, left }) {
  const { n, k } = moveAt(t, MOVE_TIMES, 0.24);
  const state = tween(run, n, k);

  say(ctx, 9, [name], { x: left, y: 232, size: 44, align: "left" });
  for (const value of [3, 2, 1]) {
    const at = MOVE_TIMES[run.steps.findIndex((s) => s.state.penned.includes(value))];
    sheepIcon(ctx, env, left + WIDTH - value * 70 + 10, 180, value, at === undefined ? -1 : t - at - 0.12);
  }

  card(ctx, left, TOP, WIDTH, HEIGHT, () => {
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
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.roundRect(x * TILE + 4, y * TILE + 4, TILE - 8, TILE - 8, 18);
      ctx.stroke();
    }
  });
}

function message(ctx, t, { from, to, text }, options) {
  if (t < from || t >= to) return;
  ctx.save();
  ctx.globalAlpha = 1 - ramp(t, to - 0.2, to);
  quote(ctx, t - from, { text, y: TOP + HEIGHT + 58, ...options });
  ctx.restore();
}

function scene(ctx, t, env) {
  if (t > ENTER) {
    const middle = (left) => left + WIDTH / 2;
    const y = TOP + HEIGHT;
    fade(ctx, out(ramp(t, ENTER, ENTER + 0.35)), (all) => {
      side(all, t, env, { run: runs.haiku, name: "Haiku 5.5", left: SIDES.haiku });
      lookHere(all, ...place(SIDES.haiku, 3, 4), ramp(t, THIRD + 0.35, RESULT), { color: COLOR.fail, radius: 76 });
      stamp(all, t - RESULT, { x: middle(SIDES.haiku), y, passed: false, note: "2 of 3 sheep" });
      // Everything but Haiku's board steps back for the apology.
      fade(all, 1 - 0.5 * inOut(ramp(t, SORRY - 0.12, SORRY + 0.2)), (rest) => {
        side(rest, t, env, { run: runs.opus, name: "Opus 5.6", left: SIDES.opus });
        say(rest, 9, ["Moves left"], { y: 470, size: 44, color: COLOR.quiet });
        say(rest, 9, [String(18 - moveAt(t, MOVE_TIMES).n)], { y: 640, size: 190 });
        lookHere(rest, ...place(SIDES.opus, ...PEN), ramp(t, THIRD, THIRD + 0.45), { color: COLOR.win, radius: 76 });
        stamp(rest, t - RESULT, { x: middle(SIDES.opus), y, passed: true, note: "3 of 3 sheep" });
      });
    });

    message(ctx, t, CHECKED, { x: 744, width: 1080, label: "Opus 5.6, agent P2 to its team" });
    message(ctx, t, REGRET, { x: SIDES.haiku, width: WIDTH, label: "Haiku 5.5, agent P1 to its team" });
    say(ctx, t - ENTER - 0.05, ["4 agents, 18 moves"], { x: 1824, y: 146, size: 52, align: "right" });
    say(ctx, t - ENTER - 0.05, ["Real replays, one attempt per model"], { x: 1824, y: 88, size: 36, align: "right", color: COLOR.quiet, stagger: 0.03 });
  }
  chapter(ctx, t, 3, "Multi-agent coordination");
}

export default {
  id: "multiplayer",
  async load(env) {
    const [haiku, opus] = await Promise.all([env.replay("multi_agent_4p/haiku"), env.replay("multi_agent_4p/opus")]);
    check(opus, CHECKED);
    check(haiku, REGRET);
    runs = { haiku, opus };
  },
  draw(ctx, t, env) {
    backdrop(ctx, START + t);
    // The next scene opens on an empty page, so this one leaves before the cut.
    fade(ctx, 1 - ramp(t, env.duration - 0.15, env.duration - 0.02), (page) => scene(page, t, env));
  },
};
