import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { clamp, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { firstSecond, rom, transcript } from "../game.js";

const at = (beat) => beat * BEAT;
const WROTE = at(3.5);
/** From here the real second plays for exactly one second. The song is silent under it: see SILENCES in the score. */
export const SECOND = at(5.5);
const RIGHT = at(8);
const [LEFT, WIDE, MIDDLE] = [96, 1728, 560];

/** Rows of `bytes`, as a hex dump. */
function dump(ctx, bytes, from, rows, x, y, size, colour) {
  ctx.fillStyle = colour;
  ctx.font = `400 ${size}px "${FONT.mono}"`;
  for (let row = 0; row < rows; row++) {
    const line = Array.from(bytes.subarray(from + row * 32, from + row * 32 + 32), (v) => v.toString(16).padStart(2, "0"));
    ctx.fillText(line.join(" "), x, y + row * size * 1.5);
  }
}

export default {
  id: "sound",
  hits: [[RIGHT, 0.4]],

  async load() {
    this.rom = await rom();
    this.samples = await firstSecond();
    const calls = await transcript("extract_audio/rollouts/claude-opus-5-6", "20261223T070909Z-extract_audio-claude-opus-5-6");
    const command = calls.map((call) => call.arguments?.command ?? "").find((text) => text.includes("cat > emu.py"));
    // Whole lines of emu.py exactly as Opus 5.6 wrote them: the ROM goes in, then the parts of the console.
    const source = command.slice(command.indexOf("cat > emu.py")).split("\n").slice(1);
    const parts = ["rom=", "def iow(", "def dodma(", "def fifotick(", "def events(", "def thumb(", "def arm(", "def compile_block("];
    this.code = parts.map((start) => source.find((line) => line.startsWith(start)));
    if (this.code.some((line) => !line)) throw new Error("the recorded emulator was not found");
  },

  draw(ctx, t) {
    backdrop(ctx, 960, 560);
    if (t < SECOND - 1e-6) this.write(ctx, t);
    else this.play(ctx, t);
    chapter(ctx, t, 3, "REBUILD THE SOUND");
  },

  write(ctx, t) {
    dump(ctx, this.rom, 0x8c00 + 32 * Math.floor(t * 40), 20, 96, 236, 30, "rgba(143, 208, 255, 0.13)");
    if (t < WROTE - 1e-6) {
      ctx.save();
      arrive(ctx, t, 0.7);
      caption(ctx, [["NO SOURCE CODE.", COLOR.paper]], 96, 520, 150);
      caption(ctx, [["NO EMULATOR.", COLOR.gold]], 96, 710, 150);
      ctx.restore();
      return;
    }
    ctx.fillStyle = "#151821";
    ctx.strokeStyle = "#39415a";
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(96, 200, 1728, 620, 18);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#a9adba";
    ctx.font = `700 34px "${FONT.mono}"`;
    ctx.fillText("emu.py, some of its lines", 136, 256);
    ctx.textAlign = "right";
    ctx.font = `400 32px "${FONT.body}"`;
    ctx.fillText("code by Claude Opus 5.6", 1784, 256);
    ctx.textAlign = "left";
    ctx.font = `700 46px "${FONT.mono}"`;
    let left = Math.floor(this.code.join("").length * ramp(t, WROTE + 0.02, SECOND - 0.25));
    this.code.forEach((line, row) => {
      ctx.fillStyle = COLOR.win;
      ctx.fillText(line.slice(0, Math.max(0, left)), 136, 344 + row * 62);
      left -= line.length;
    });
    caption(ctx, [["SO BOTH MODELS ", COLOR.paper], ["WROTE ONE.", COLOR.gold]], 96, 966, 104);
  },

  /** The wave, drawn as fast as it sounds. */
  play(ctx, t) {
    const k = clamp(t - SECOND);
    const count = 216;
    const step = WIDE / count;
    const window = this.samples.length / count;
    const done = t >= RIGHT - 1e-6;
    for (let i = 0; i < count; i++) {
      const part = this.samples.subarray(i * window, (i + 1) * window);
      const reach = Math.max(3, (Math.max(...part) - Math.min(...part)) * 1.75);
      ctx.fillStyle = i / count <= k ? (done ? COLOR.win : COLOR.gold) : "#2a2e39";
      ctx.globalAlpha = done ? 0.45 : 1;
      ctx.fillRect(LEFT + i * step + 1, MIDDLE - reach / 2, step - 3, reach);
    }
    ctx.globalAlpha = 1;
    if (!done) {
      ctx.fillStyle = COLOR.paper;
      ctx.fillRect(LEFT + WIDE * k - 3, MIDDLE - 230, 6, 460);
    }
    const shown = Math.round(this.samples.length * k).toLocaleString("en-US");
    caption(ctx, [["THE GAME'S FIRST SECOND", COLOR.paper]], 96, 270, 72);
    caption(ctx, [[shown, done ? COLOR.win : COLOR.hot], [done ? " SAMPLES. ALL EXACT." : " SAMPLES", COLOR.paper]], 96, 940, 104);
    stamp(ctx, t - RIGHT, { x: 960, y: MIDDLE, passed: true, note: "BOTH MODELS", scale: 1.15 });
  },
};
