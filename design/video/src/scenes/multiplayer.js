import { inOut, lerp, noise, out, outBack, ramp } from "../lib/ease.js";
import { COLOR, FONT } from "../lib/theme.js";
import { alpha, backdrop, bubble, burst, challengeTitle, moveAt, shake, tween, type } from "../lib/versus.js";
import { BEAT } from "../timeline.js";

const beat = (n) => n * BEAT;
const SPLIT = beat(4);
const MOVE_TIMES = [4.5, 5.25, 5.75, 6, 6.25, 6.5, 6.75, 7, 7.25, 7.5, 7.75, 8, 8.75, 9.25, 9.75, 10.25, 11, 13].map(beat);
const LAST = MOVE_TIMES[17];
const RESULT = beat(13.9);
const TILE = 84;
const BOARD = { x: 72, y: 372, width: 8 * TILE, height: 6 * TILE };
const BUBBLE_Y = 806;

// Each quote is cut from the message sent with that move. load() checks it against the replay.
const QUOTES = {
  haiku: [
    { move: 15, from: beat(9.75), to: beat(10.95), text: "Only 4 moves left..." },
    { move: 17, from: beat(11), to: beat(13.8), text: "...the win is not reachable in the remaining moves..." },
    { move: 17, from: RESULT, to: beat(17), text: "Sorry team..." },
  ],
  opus: [
    { move: 1, from: beat(4.5), to: beat(6.2), text: "Full 18-move plan..." },
    { move: 2, from: beat(6.25), to: beat(9.5), text: "I checked P1's plan step by step: it works, no errors." },
    { move: 18, from: beat(13), to: beat(17), text: "Walking into the pen for the win.", size: 37 },
  ],
};

let runs;

function check(run, quotes) {
  for (const { move, text } of quotes) {
    const said = run.steps[move - 1].message;
    if (!said.includes(text.replaceAll("...", ""))) throw new Error(`move ${move} never said: ${text}`);
  }
}

function sheepIcon(ctx, env, x, y, size, value, lit, pop) {
  ctx.save();
  ctx.translate(x + size / 2, y + size / 2);
  ctx.scale(1 + 0.6 * pop, 1 + 0.6 * pop);
  ctx.globalAlpha *= lit ? 1 : 0.4;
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

function counter(ctx, t, n, won) {
  const left = 18 - n;
  const since = n ? t - MOVE_TIMES[n - 1] : 1;
  const kick = 1 - out(ramp(since, 0, 0.22));
  const throb = left === 1 ? 0.1 * Math.abs(Math.sin((t / BEAT) * Math.PI)) : 0;
  const color = won ? COLOR.win : left <= 5 ? COLOR.fail : left <= 9 ? COLOR.gold : COLOR.paper;
  ctx.save();
  ctx.font = `184px "${FONT.display}"`;
  const width = ctx.measureText(String(left)).width;
  ctx.restore();
  type(ctx, "MOVES", 722 - width, 258, 32, { align: "right", color });
  type(ctx, "LEFT", 722 - width, 296, 32, { align: "right", color });
  ctx.save();
  ctx.translate(744 - width / 2, 285);
  ctx.scale(1 + 0.3 * kick + throb, 1 + 0.3 * kick + throb);
  type(ctx, String(left), 0, 66, 184, { align: "center", color, glow: left <= 5 ? color : undefined });
  ctx.restore();
}

function result(ctx, t, won) {
  const k = ramp(t, RESULT, RESULT + 0.25);
  if (k <= 0) return;
  const color = won ? COLOR.win : COLOR.fail;
  const cx = BOARD.x + BOARD.width / 2;
  ctx.save();
  ctx.translate(cx, 560);
  ctx.rotate(won ? -0.05 : 0.05);
  const size = lerp(3, 1, outBack(k)) * (1 + 0.02 * Math.sin(t * 9));
  ctx.scale(size, size);
  ctx.globalAlpha = k;
  ctx.fillStyle = alpha(COLOR.ink, 0.92);
  ctx.strokeStyle = color;
  ctx.lineWidth = 12;
  ctx.shadowColor = color;
  ctx.shadowBlur = 50;
  ctx.beginPath();
  ctx.roundRect(-330, -128, 660, 250, 26);
  ctx.fill();
  ctx.stroke();
  ctx.shadowBlur = 0;
  type(ctx, won ? "WON" : "FAILED", 0, 28, 150, { align: "center", color });
  type(ctx, won ? "3/3 SHEEP" : "2/3 SHEEP", 0, 98, 58, { align: "center" });
  ctx.restore();
}

function side(ctx, t, env, { run, name, quotes, won, focus }) {
  const { n, k } = moveAt(t, MOVE_TIMES, n18(t) ? 0.42 : 0.2);
  const state = tween(run, n, k);
  const recorded = n ? run.steps[n - 1].state : run.initial_state;
  const quote = quotes.find((q) => t >= q.from && t < q.to);
  const over = t >= RESULT;

  type(ctx, "CLAUDE", BOARD.x, 214, 36, { color: alpha(COLOR.paper, 0.75) });
  type(ctx, name, BOARD.x, 264, 48);
  for (const value of [3, 2, 1]) {
    const at = MOVE_TIMES[run.steps.findIndex((s) => s.state.penned.includes(value))];
    const landed = at !== undefined && t >= at + 0.12;
    sheepIcon(ctx, env, BOARD.x + (3 - value) * 84, 284, 72, value, landed, landed ? 1 - ramp(t, at + 0.12, at + 0.45) : 0);
  }
  counter(ctx, t, n, over && won);

  const glow = over ? (won ? COLOR.win : COLOR.fail) : n >= 13 ? COLOR.fail : COLOR.hot;
  ctx.save();
  ctx.shadowColor = glow;
  ctx.shadowBlur = 40;
  ctx.fillStyle = glow;
  ctx.fillRect(BOARD.x - 8, BOARD.y - 8, BOARD.width + 16, BOARD.height + 16);
  ctx.restore();
  ctx.save();
  ctx.beginPath();
  ctx.rect(BOARD.x, BOARD.y, BOARD.width, BOARD.height);
  ctx.clip();
  ctx.translate(BOARD.x, BOARD.y - TILE);
  env.drawState(ctx, state, env.sprites, { tile: TILE, frame: Math.floor(t * 7) });
  if (n && !over) {
    const { player } = run.steps[n - 1].action;
    const [x, y] = state.players[player];
    ctx.strokeStyle = COLOR.players[player];
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.roundRect(x * TILE + 2, y * TILE + 2, TILE - 4, TILE - 4, 14);
    ctx.stroke();
  }
  if (over && !won) {
    ctx.globalCompositeOperation = "saturation";
    ctx.fillStyle = `rgba(128,128,128,${0.9 * ramp(t, RESULT, RESULT + 0.3)})`;
    ctx.fillRect(0, 0, BOARD.width, 8 * TILE);
  }
  ctx.restore();

  run.steps.forEach((step, i) => {
    const before = i ? run.steps[i - 1].state : run.initial_state;
    const at = MOVE_TIMES[i] + 0.1;
    if (step.state.penned.length > before.penned.length) {
      burst(ctx, BOARD.x + 4.5 * TILE, BOARD.y + 3.5 * TILE, ramp(t, at, at + 0.5), { seed: i, reach: 170, color: COLOR.win });
    }
  });
  result(ctx, t, won);
  if (quote) {
    const { player } = run.steps[quote.move - 1].action;
    const [x, y] = state.players[player] ?? recorded.players[player];
    bubble(ctx, {
      text: quote.text,
      size: quote.size,
      player,
      x: 0,
      y: BUBBLE_Y,
      width: 816,
      target: [BOARD.x + (x + 0.5) * TILE, BOARD.y + (y - 0.15) * TILE],
      enter: ramp(t, quote.from, quote.from + 0.16),
    });
  }
  if (focus < 1) {
    ctx.fillStyle = alpha(COLOR.ink, 0.5 * (1 - focus));
    ctx.fillRect(-60, 170, 936, 840);
  }
}

const n18 = (t) => t >= LAST;

/** 1 when a side has the viewer's eye, 0 when it is dimmed. */
function focusOf(t, id) {
  const swap = inOut(ramp(t, beat(9.45), beat(9.75)));
  const both = inOut(ramp(t, beat(12.2), beat(12.7)));
  return Math.max(id === "opus" ? 1 - swap : swap, both);
}

function intro(ctx, t, env) {
  const from = 0.82;
  const k = ramp(t, from, from + 0.2);
  if (t > SPLIT + 0.2) return;
  const leave = out(ramp(t, SPLIT, SPLIT + 0.2));
  ctx.save();
  ctx.globalAlpha = 1 - leave;
  ctx.translate(960, 540);
  ctx.scale(1 + leave, 1 + leave);
  ctx.imageSmoothingEnabled = false;
  for (let i = 0; i < 4; i++) {
    const run = out(ramp(t, 0.08 + (3 - i) * 0.05, 0.5 + (3 - i) * 0.05));
    const rise = inOut(ramp(t, 0.7, 1));
    const pop = rise;
    const size = lerp(270, 230, rise);
    const x = lerp((i - 1.5) * 330 - 1900 * (1 - run), (i - 1.5) * 290, rise);
    const y = lerp(300, -180, rise) - 26 * Math.abs(Math.sin((t / BEAT) * Math.PI + i * 0.5));
    ctx.fillStyle = alpha(COLOR.players[i], 0.25);
    ctx.beginPath();
    ctx.arc(x, -180, 125 * pop, 0, Math.PI * 2);
    ctx.fill();
    ctx.drawImage(env.sprites.carrots[i], 0, 0, 64, 64, x - size / 2, y - size / 2, size, size);
  }
  ctx.globalAlpha = k * (1 - leave);
  type(ctx, "4 AGENTS.", 0, 130, 170 * lerp(1.8, 1, outBack(k)), { align: "center" });
  const second = ramp(t, 1.02, 1.22);
  ctx.globalAlpha = second * (1 - leave);
  type(ctx, "18 MOVES.", 0, 310, 170 * lerp(1.8, 1, outBack(second)), { align: "center", color: COLOR.hot, glow: COLOR.hot });
  ctx.restore();
}

export default {
  id: "multiplayer",
  async load(env) {
    const [haiku, opus] = await Promise.all([env.replay("multi_agent_4p/haiku"), env.replay("multi_agent_4p/opus")]);
    check(haiku, QUOTES.haiku);
    check(opus, QUOTES.opus);
    runs = { haiku, opus };
  },
  draw(ctx, t, env) {
    backdrop(ctx, t, t >= MOVE_TIMES[12] && t < RESULT ? COLOR.fail : COLOR.hot, 0.14);
    ctx.save();
    ctx.translate(...shake(t, [[0.18, 16], [0.92, 8], [1.12, 10], [SPLIT, 20], [MOVE_TIMES[16], 10], [RESULT + 0.1, 28]]));

    if (t >= SPLIT) {
      const slide = out(ramp(t, SPLIT, SPLIT + 0.3));
      const zoom = 1 + 0.025 * inOut(ramp(t, MOVE_TIMES[16], LAST));
      ctx.translate(960, 600);
      ctx.scale(zoom, zoom);
      ctx.translate(-960, -600);
      ctx.save();
      ctx.translate(96 - 1000 * (1 - slide), 0);
      side(ctx, t, env, { run: runs.haiku, name: "HAIKU 5.5", quotes: QUOTES.haiku, won: false, focus: focusOf(t, "haiku") });
      ctx.restore();
      ctx.save();
      ctx.translate(1008 + 1000 * (1 - slide), 0);
      side(ctx, t, env, { run: runs.opus, name: "OPUS 5.6", quotes: QUOTES.opus, won: true, focus: focusOf(t, "opus") });
      ctx.restore();

      ctx.save();
      ctx.shadowColor = COLOR.hot;
      ctx.shadowBlur = 30;
      ctx.fillStyle = COLOR.hot;
      ctx.fillRect(957, 190 + 600 * (1 - slide), 6, 790 * slide);
      ctx.restore();
      type(ctx, "4 AGENTS EACH. 18 MOVES.", 1824, 142, 50, { align: "right", color: alpha(COLOR.paper, slide) });
      type(ctx, "Real replays. One attempt per model.", 960, 1040, 32, {
        align: "center", font: FONT.body, weight: 700, color: alpha(COLOR.paper, 0.8 * slide),
      });
      for (let i = 0; i < 70; i++) {
        const age = t - RESULT - 0.25 * noise(i + 400);
        if (age < 0) continue;
        ctx.save();
        ctx.translate(1380 + (noise(i) - 0.5) * 1500 * out(Math.min(1, age)), 500 - 620 * noise(i + 9) * out(Math.min(1, age * 1.4)) + 420 * age * age);
        ctx.rotate(age * 9 * (noise(i + 3) - 0.5));
        ctx.fillStyle = [COLOR.win, COLOR.gold, COLOR.hot, COLOR.paper][i % 4];
        if (ctx.getTransform().e > 960) ctx.fillRect(-10, -6, 20, 12);
        ctx.restore();
      }
    }
    intro(ctx, t, env);
    challengeTitle(ctx, t, "3", "TEAM UP");
    ctx.restore();

    const danger = ramp(t, MOVE_TIMES[12], MOVE_TIMES[16]) * (t < RESULT ? 1 : 0) * (1 - ((t / BEAT) % 1)) ** 2;
    if (danger > 0) {
      const edge = ctx.createRadialGradient(960, 540, 760, 960, 540, 1150);
      edge.addColorStop(0, alpha(COLOR.fail, 0));
      edge.addColorStop(1, alpha(COLOR.fail, 0.5 * danger));
      ctx.fillStyle = edge;
      ctx.fillRect(0, 0, 1920, 1080);
    }

    for (const [at, power] of [[0.12, 0.5], [SPLIT, 0.7], [RESULT, 0.55]]) {
      const k = 1 - ramp(t, at, at + 0.2);
      if (t >= at && k > 0) {
        ctx.fillStyle = `rgba(255,255,255,${power * k * k})`;
        ctx.fillRect(0, 0, 1920, 1080);
      }
    }
  },
};
