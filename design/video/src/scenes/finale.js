import { blend, drawCarrot, drawCell, drawHole, drawSheep, loadHoleArt } from "../lib/actors.js";
import { stamp } from "../lib/chapter.js";
import { lerp, out, outBack, ramp } from "../lib/ease.js";
import { drawLogo, drawLoop, headline } from "../lib/logo.js";
import { COLOR, FONT, fit } from "../lib/theme.js";
import { BEAT, HEIGHT, WIDTH } from "../timeline.js";

const AUTHOR = 2 * BEAT;
const BUILD = AUTHOR + 0.4;
const PLAY = 4 * BEAT;
const WON = 5 * BEAT;
// The recorded run in fast forward: the step it is on at each time. It slows down for the last moves, and wins on the beat.
const RUN = [[BUILD + 0.3, 0], [PLAY + 0.09, 14], [WON, 20]];
const CALL = 6 * BEAT;
const TILE = 116;
const SHEET = { x: 990, y: 176 };
const HOLES = "derived_tasks/add_hole_mechanic";
const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];
const INKS = { "#": "#cfe8bd", "~": "#6ea8ee", ".": "#5f8f63", P: COLOR.gold, "@": COLOR.hot, s: COLOR.paper, h: "#c9a7ff" };

/** The level file of a board, in the game's own format of two characters a cell. */
function levelFile({ grid, sheep, holes, players }) {
  const cells = grid.map((row) => [...row].map((cell) => (cell === "P" ? "P." : cell + cell)));
  for (const [x, y, value] of sheep) cells[y][x] = `s${value}`;
  for (const [x, y, depth] of holes) cells[y][x] = `h${depth}`;
  for (const [x, y] of players) cells[y][x] = "@.";
  return cells.map((row) => row.join(""));
}

export default {
  id: "finale",
  hits: [[PLAY, 0.3], [WON, 0.7], [CALL, 0.6]],

  async load(env) {
    this.art = await loadHoleArt(env);
    const haiku = `${env.LEVEL}/${HOLES}/rollouts/claude-haiku-5-5/20261223T060843Z-add_hole_mechanic-claude-haiku-5-5/replay.json`;
    // The level, and the 20 winning moves on it, are Haiku 5.5's own.
    const run = await (await fetch(haiku)).json();
    this.states = [run.initial_state, ...run.steps.map((step) => step.state)];
    this.file = levelFile(this.states[0]);
  },

  draw(ctx, t, env) {
    this.field(ctx);
    const spin = 0.02 + t * 0.09;
    if (t < AUTHOR - 1e-6) drawLogo(ctx, { x: 960, y: 542, progress: ramp(t, -0.1, 0.36), sprites: env.sprites, spin });
    else if (t < CALL - 1e-6) this.pitch(ctx, t, env);
    else this.call(ctx, env, spin);
  },

  /** The game's own checkered field, at night. */
  field(ctx) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    ctx.fillStyle = "rgba(58, 122, 62, 0.07)";
    for (let y = 0; y < 9; y++) for (let x = y % 2; x < 16; x += 2) ctx.fillRect(x * 120, y * 120, 120, 120);
  },

  pitch(ctx, t, env) {
    this.author(ctx, t, env);
    const say = (text, at, y, size, style) => {
      const k = ramp(t, at - 0.02, at + 0.18);
      if (k <= 0) return;
      ctx.save();
      ctx.globalAlpha = Math.min(1, k * 2.5);
      ctx.translate(92, y);
      const land = 0.8 + 0.2 * outBack(k);
      ctx.scale(land, land);
      headline(ctx, text, 0, 0, size, { align: "left", ...style });
      ctx.restore();
    };
    if (t < PLAY - 1e-6) {
      say("Your", AUTHOR, 510, 270);
      say("level", AUTHOR + 0.06, 760, 270);
    } else {
      say("Agents", PLAY, 510, fit(ctx, "Agents", 800), { fill: COLOR.hot });
      say("playtest it", PLAY + 0.05, 710, fit(ctx, "playtest it", 810), { fill: COLOR.hot });
    }
    stamp(ctx, t - WON, { x: SHEET.x + 516, y: SHEET.y + 330, passed: true, note: `${this.states.length - 1} moves` });
  },

  /** A level file, in which two characters make one cell, turns into the board it describes, and an agent plays it. */
  author(ctx, t, env) {
    const { x: left, y: top } = SHEET;
    const [columns, rows] = [this.file[0].length / 2, this.file.length];
    ctx.fillStyle = "#151821";
    ctx.beginPath();
    ctx.roundRect(left - 24, top - 84, columns * TILE + 48, rows * TILE + 108, 22);
    ctx.fill();
    ctx.fillStyle = "#a9adba";
    ctx.font = `700 40px "${FONT.mono}"`;
    const live = t >= RUN[0][0];
    const step = t < RUN[1][0] ? lerp(0, RUN[1][1], ramp(t, RUN[0][0], RUN[1][0])) : lerp(RUN[1][1], RUN[2][1], ramp(t, RUN[1][0], RUN[2][0]));
    ctx.fillText(t < PLAY - 1e-6 ? "levels/hole_level.txt" : `Haiku 5.5, move ${Math.floor(step + 1e-6)}`, left, top - 26);
    const cast = [];
    this.file.forEach((row, y) => {
      for (let x = 0; x < columns; x++) {
        const code = row.slice(2 * x, 2 * x + 2);
        const at = BUILD + (x + y) * 0.022;
        const k = ramp(t, at, at + 0.12);
        const [cx, cy] = [left + (x + 0.5) * TILE, top + (y + 0.5) * TILE];
        if (k < 1) {
          ctx.save();
          ctx.globalAlpha = 1 - k;
          ctx.fillStyle = INKS[code[0]];
          ctx.font = `700 ${TILE * 0.8}px "${FONT.mono}"`;
          ctx.textAlign = "center";
          ctx.fillText(code, cx, cy + TILE * 0.28);
          ctx.restore();
        }
        if (k <= 0) continue;
        const size = TILE * out(k);
        drawCell(ctx, env.sprites, "#~P".includes(code[0]) ? code[0] : ".", cx - size / 2, cy - size / 2, size, (x + y) % 2);
        if (code[0] === "h" && !live) drawHole(ctx, this.art, cx - size / 2, cy - size / 2, size, Number(code[1]));
        if (code[0] === "s" || code[0] === "@") cast.push([code, cx, cy, size]);
      }
    });
    const frame = Math.floor(t * 9);
    if (live) {
      this.playtest(ctx, env, step, frame);
      return;
    }
    for (const [code, cx, cy, size] of cast) {
      if (code[0] === "s") drawSheep(ctx, env.sprites, cx, cy, size * 1.12, { value: Number(code[1]), frame });
      else drawCarrot(ctx, env.sprites, cx, cy, size * 1.1, { frame });
    }
  },

  playtest(ctx, env, step, frame) {
    const scene = blend(this.states, step);
    const place = ([x, y]) => [SHEET.x + (x + 0.5) * TILE, SHEET.y + (y + 0.5) * TILE];
    for (const [x, y, depth] of scene.holes) drawHole(ctx, this.art, SHEET.x + x * TILE, SHEET.y + y * TILE, TILE, depth);
    const cast = [...scene.sheep, ...scene.players].sort((a, b) => a.y - b.y);
    for (const { x, y, value, gone = 0, dx } of cast) {
      if (gone > 0.85) continue;
      if (value) drawSheep(ctx, env.sprites, ...place([x, y]), TILE * 1.12 * (1 - gone), { value, frame });
      else drawCarrot(ctx, env.sprites, ...place([x, y]), TILE * 1.1, { frame, flip: dx < 0 });
    }
  },

  /** The end card. Everything but the runners holds still from its first frame to its last. */
  call(ctx, env, spin) {
    ctx.save();
    ctx.translate(490, 218);
    drawLoop(ctx, { sprites: env.sprites, spin, rx: 340, ry: 165, width: 54, size: 120 });
    ctx.restore();
    headline(ctx, "Cooperative", 960, 142, 118, { align: "left" });
    headline(ctx, "Game Evals", 960, 262, 118, { align: "left" });
    headline(ctx, "Forever", 960, 382, 118, { fill: COLOR.hot, align: "left" });
    headline(ctx, "Author an eval today", 960, 612, fit(ctx, "Author an eval today", 1800), { fill: COLOR.gold });

    ctx.fillStyle = "#151821";
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(44, 704, 1832, 316, 40);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = COLOR.paper;
    ctx.textAlign = "center";
    ctx.font = `700 92px "${FONT.mono}"`;
    ctx.fillText(REPO[0], 960, 830);
    ctx.font = `700 97px "${FONT.mono}"`;
    ctx.fillText(REPO[1], 960, 960);
  },
};
