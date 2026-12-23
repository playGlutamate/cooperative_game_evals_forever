import { drawCarrot, drawCell, drawHole, drawRun, drawSheep, loadHoleArt } from "../lib/actors.js";
import { clamp, out, ramp } from "../lib/ease.js";
import { drawLogo, drawLoop, slab } from "../lib/logo.js";
import { COLOR, FONT } from "../lib/theme.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../timeline.js";

const AUTHOR = 2.25 * BEAT;
const BUILD = AUTHOR + 0.5;
const PLAY = 4.75 * BEAT;
const OPEN = 6 * BEAT;
const CALL = 8 * BEAT;
const TILE = 116;
const SHEET = { x: 868, y: 176 };
const HOLES = "derived_tasks/add_hole_mechanic";
const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];
const GREY = "#4a4c58";
const INKS = { "#": "#cfe8bd", "~": "#6ea8ee", ".": "#5f8f63", P: COLOR.gold, "@": COLOR.hot, s: COLOR.paper, h: "#c9a7ff" };

/** The level file that the fourth test's reference solution adds, read out of its patch. */
function levelFile(patch) {
  const lines = patch.split("\n");
  const start = lines.findIndex((line) => line.startsWith("+++") && line.endsWith("levels/hole_level.txt"));
  const body = lines.slice(start + 2);
  return body.slice(0, body.findIndex((line) => !line.startsWith("+"))).map((line) => line.slice(1));
}

const statesOf = (run) => [run.initial_state, ...run.steps.map((step) => step.state)];

export default {
  id: "finale",

  async load(env) {
    this.art = await loadHoleArt(env);
    this.file = levelFile(await (await fetch(`${env.LEVEL}/${HOLES}/task/solution/holes.patch`)).text());
    const haiku = `${env.LEVEL}/${HOLES}/rollouts/claude-haiku-5-5/20261223T060843Z-add_hole_mechanic-claude-haiku-5-5/replay.json`;
    // Recorded runs on four different boards. The first two boards were designed by the models that play them.
    this.runs = [
      { states: statesOf(await env.replay("add_hole_mechanic/opus")), from: 12 },
      { states: statesOf(await (await fetch(haiku)).json()), from: 2 },
      { states: statesOf(await env.replay("multi_agent_4p/opus")), from: 2 },
      { states: statesOf(await env.replay("play_visual/opus")), from: 0 },
    ];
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
    const lines = [
      [["YOUR LEVEL."], AUTHOR, 300, [690], COLOR.paper, GREY],
      [["AI AGENTS", "PLAY IT."], PLAY, 510, [690, 560], COLOR.hot, "#7d1f04"],
      [["OPEN SOURCE."], OPEN, 860, [690], COLOR.gold, "#6b4a00"],
    ];
    for (const [words, at, y, widths, fill, side] of lines) {
      const k = out(ramp(t, at - 0.06, at + 0.12));
      if (k <= 0) continue;
      ctx.save();
      ctx.globalAlpha = k;
      words.forEach((text, i) => slab(ctx, text, 96, y + i * 145 + 30 * (1 - k), widths[i], { fill, side, align: "left" }));
      ctx.restore();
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
    const cell = { width: 468, height: 440, gap: 24 };
    this.runs.forEach(({ states, from }, i) => {
      const k = out(ramp(t, PLAY + i * 0.07 - 0.05, PLAY + i * 0.07 + 0.15));
      if (k <= 0) return;
      const { grid } = states[0];
      const tile = Math.floor(Math.min(cell.width / grid[0].length, cell.height / grid.length));
      const x = 868 + (i % 2) * (cell.width + cell.gap) + (cell.width - tile * grid[0].length) / 2;
      const y = 88 + Math.floor(i / 2) * (cell.height + cell.gap) + (cell.height - tile * grid.length) / 2;
      ctx.save();
      ctx.globalAlpha = clamp(k * 1.5);
      ctx.translate(x, y + 60 * (1 - k));
      drawRun(ctx, env.sprites, states, from + Math.max(0, t - PLAY - 0.2) * 8, { tile, frame: Math.floor(t * 9) + i, art: this.art });
      ctx.restore();
    });
  },

  /** The end card. Everything but the runners holds still from its first frame to its last. */
  call(ctx, env, spin) {
    ctx.save();
    ctx.translate(480, 250);
    drawLoop(ctx, { sprites: env.sprites, spin, rx: 360, ry: 180, width: 56, size: 126 });
    ctx.restore();
    slab(ctx, "COOPERATIVE", 960, 176, 640, { align: "left", side: GREY });
    slab(ctx, "GAME EVALS", 960, 296, 864, { align: "left", side: GREY });
    slab(ctx, "FOREVER", 960, 406, 600, { align: "left", fill: COLOR.hot, side: "#7d1f04" });

    slab(ctx, "AUTHOR AN EVAL TODAY", 960, 602, 1728, { fill: COLOR.gold, side: "#6b4a00" });
    ctx.textAlign = "center";
    ctx.fillStyle = COLOR.paper;
    ctx.font = `64px "${FONT.display}"`;
    ctx.fillText("MAKE A LEVEL. SEE IF AI CAN BEAT IT.", 960, 706);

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
