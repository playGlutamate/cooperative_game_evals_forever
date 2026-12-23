import { drawCarrot, drawCell, drawHole, drawRun, drawSheep, loadHoleArt } from "../lib/actors.js";
import { clamp, lerp, out, ramp } from "../lib/ease.js";
import { drawLogo, drawLoop, slab } from "../lib/logo.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BEAT, HEIGHT, WIDTH } from "../timeline.js";

const AUTHOR = 2.5 * BEAT;
const BUILD = AUTHOR + 0.4;
const PLAY = 4.5 * BEAT;
const OPEN = 6 * BEAT;
const CALL = 8 * BEAT;
const TILE = 116;
const SHEET = { x: 990, y: 176 };
// Three boards side by side. The level from the file takes the middle one.
const SLOT = { width: 560, gap: 24, middle: 578 };
const HOLES = "derived_tasks/add_hole_mechanic";
const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];
const GREY = "#4a4c58";
const EMBER = "#7d1f04";
const INKS = { "#": "#cfe8bd", "~": "#6ea8ee", ".": "#5f8f63", P: COLOR.gold, "@": COLOR.hot, s: COLOR.paper, h: "#c9a7ff" };

/** The level file of a board, in the game's own format of two characters a cell. */
function levelFile({ grid, sheep, holes, players }) {
  const cells = grid.map((row) => [...row].map((cell) => (cell === "P" ? "P." : cell + cell)));
  for (const [x, y, value] of sheep) cells[y][x] = `s${value}`;
  for (const [x, y, depth] of holes) cells[y][x] = `h${depth}`;
  for (const [x, y] of players) cells[y][x] = "@.";
  return cells.map((row) => row.join(""));
}

const statesOf = (run) => [run.initial_state, ...run.steps.map((step) => step.state)];

export default {
  id: "finale",

  async load(env) {
    this.art = await loadHoleArt(env);
    const haiku = `${env.LEVEL}/${HOLES}/rollouts/claude-haiku-5-5/20261223T060843Z-add_hole_mechanic-claude-haiku-5-5/replay.json`;
    // Recorded runs on three different boards. The hole levels, and the winning moves on them, are the models' own.
    this.runs = [
      { states: statesOf(await env.replay("add_hole_mechanic/opus")), from: 12 },
      { states: statesOf(await (await fetch(haiku)).json()), from: 0 },
      { states: statesOf(await env.replay("multi_agent_4p/opus")), from: 2 },
    ];
    this.file = levelFile(this.runs[1].states[0]);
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
    if (t < PLAY - 1e-6) this.author(ctx, t, env);
    else this.library(ctx, t, env);
    const say = (text, at, y, width, style) => {
      const k = out(ramp(t, at - 0.04, at + 0.12));
      if (k <= 0) return;
      ctx.save();
      ctx.globalAlpha = k;
      slab(ctx, text, 96, y + 24 * (1 - k), width, { align: "left", ...style });
      ctx.restore();
    };
    if (t < PLAY - 1e-6) {
      say("YOUR", AUTHOR, 530, 760, { side: GREY });
      say("LEVEL.", AUTHOR, 720, 760, { side: GREY });
    } else {
      say("AGENTS PLAYTEST IT.", PLAY, 222, 1728, { fill: COLOR.hot, side: EMBER });
      say("OPEN SOURCE. FOR ALL GAMERS.", OPEN, 974, 1728, { fill: COLOR.gold, side: "#6b4a00" });
    }
  },

  /** A level file, in which two characters make one cell, turns into the board it describes. */
  author(ctx, t, env) {
    const { x: left, y: top } = SHEET;
    const [columns, rows] = [this.file[0].length / 2, this.file.length];
    ctx.fillStyle = "#151821";
    ctx.beginPath();
    ctx.roundRect(left - 24, top - 84, columns * TILE + 48, rows * TILE + 108, 22);
    ctx.fill();
    ctx.fillStyle = "#a9adba";
    ctx.font = `700 40px "${FONT.mono}"`;
    ctx.fillText("levels/hole_level.txt", left, top - 26);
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
        if (code[0] === "h") drawHole(ctx, this.art, cx - size / 2, cy - size / 2, size, Number(code[1]));
        if (code[0] === "s" || code[0] === "@") cast.push([code, cx, cy, size]);
      }
    });
    const frame = Math.floor(t * 9);
    for (const [code, cx, cy, size] of cast) {
      if (code[0] === "s") drawSheep(ctx, env.sprites, cx, cy, size * 1.12, { value: Number(code[1]), frame });
      else drawCarrot(ctx, env.sprites, cx, cy, size * 1.1, { frame });
    }
  },

  library(ctx, t, env) {
    const move = out(ramp(t, PLAY - 0.02, PLAY + 0.3));
    this.runs.forEach(({ states, from }, i) => {
      const [columns, rows] = [states[0].grid[0].length, states[0].grid.length];
      const hero = i === 1;
      const small = Math.floor(SLOT.width / Math.max(columns, rows));
      const rest = [960 + (i - 1) * (SLOT.width + SLOT.gap), SLOT.middle];
      const start = [SHEET.x + (columns * TILE) / 2, SHEET.y + (rows * TILE) / 2];
      const k = hero ? move : out(ramp(t, PLAY + 0.12, PLAY + 0.34));
      if (k <= 0) return;
      const tile = hero ? lerp(TILE, small, k) : small;
      const x = hero ? lerp(start[0], rest[0], k) : rest[0] + (i - 1) * 90 * (1 - k);
      const y = hero ? lerp(start[1], rest[1], k) : rest[1];
      ctx.save();
      ctx.globalAlpha = hero ? 1 : clamp(k * 1.5);
      ctx.translate(x - (columns * tile) / 2, y - (rows * tile) / 2);
      drawRun(ctx, env.sprites, states, from + Math.max(0, t - PLAY - 0.2) * 7, { tile, frame: Math.floor(t * 9), art: this.art });
      ctx.restore();
    });
  },

  /** The end card. Everything but the runners holds still from its first frame to its last. */
  call(ctx, env, spin) {
    ctx.save();
    ctx.translate(500, 250);
    drawLoop(ctx, { sprites: env.sprites, spin, rx: 360, ry: 180, width: 56, size: 126 });
    ctx.restore();
    slab(ctx, "COOPERATIVE", 960, 176, 640, { align: "left", side: GREY });
    slab(ctx, "GAME EVALS", 960, 296, 864, { align: "left", side: GREY });
    slab(ctx, "FOREVER", 960, 406, 600, { align: "left", fill: COLOR.hot, side: "#7d1f04" });

    slab(ctx, "AUTHOR AN EVAL TODAY", 960, 602, 1728, { fill: COLOR.gold, side: "#6b4a00" });
    ctx.textAlign = "center";
    ctx.fillStyle = COLOR.paper;
    ctx.font = `60px "${FONT.display}"`;
    ctx.fillText("MAKE A LEVEL. SEE IF AGENTS CAN BEAT IT.", 960, 706);

    ctx.fillStyle = "#151821";
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(100, 758, 1720, 226, 40);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = COLOR.paper;
    ctx.font = `700 58px "${FONT.mono}"`;
    ctx.fillText(REPO[0], 960, 838);
    ctx.font = `700 90px "${FONT.mono}"`;
    ctx.fillText(REPO[1], 960, 938);
  },
};
