import { chapter, stamp } from "../../lib/chapter.js";
import { clamp, inOut, lerp, out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { backdrop, card, fade, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { firstSecond, transcript } from "../game.js";
import { DENDROLOGY } from "../timeline.js";

const { start: START } = DENDROLOGY.SCENES.find((scene) => scene.id === "sound");
const OPEN = 1.05;
/** From here the real second plays for exactly one second. The song is silent under it: see SILENCES in the score. */
export const SECOND = 7.5 * BEAT;
const RIGHT = SECOND + 1;
/** The code has gone by the first of these, and the empty wave is there by the second. */
const SWAP = [SECOND - 0.15, SECOND - 0.02];
const CARD = { x: 96, y: 330, width: 1728, height: [650, 520] };
const LINES = 11;
const BARS = 200;

export default {
  id: "sound",

  async load() {
    this.samples = await firstSecond();
    const calls = await transcript("extract_audio/rollouts/claude-opus-5-6", "20261223T070909Z-extract_audio-claude-opus-5-6");
    const command = calls.map((call) => call.arguments?.command ?? "").find((text) => text.includes("cat > emu.py"));
    // The start of emu.py exactly as Opus 5.6 wrote it: the ROM goes in, then the console's memory and processor.
    this.code = command.slice(command.indexOf("cat > emu.py")).split("\n").slice(1, 1 + LINES);
    if (!this.code[2].startsWith("rom=open(")) throw new Error("the recorded emulator was not found");
  },

  draw(ctx, t) {
    backdrop(ctx, START + t);
    fade(ctx, ramp(t, OPEN, OPEN + 0.25), (layer) => {
      layer.translate(0, 40 * (1 - out(ramp(t, OPEN, OPEN + 0.5))));
      const height = lerp(...CARD.height, inOut(ramp(t, SWAP[0] - 0.15, SWAP[1])));
      card(layer, CARD.x, CARD.y, CARD.width, height, () => {
        fade(layer, 1 - ramp(t, SWAP[0] - 0.15, SWAP[0]), (inner) => this.write(inner, t));
        fade(layer, ramp(t, ...SWAP), (inner) => this.play(inner, t));
      });
    });
    say(ctx, t - OPEN, ["None supplied, so both models *wrote one*"], { x: 96, y: 280, size: 76, align: "left", stagger: 0.04, leave: SWAP[0] - 0.17 - OPEN });
    say(ctx, t - SWAP[0], ["The game's real first second of sound"], { x: 96, y: 280, size: 76, align: "left", stagger: 0.04 });
    if (t >= SWAP[0]) {
      const shown = Math.round(this.samples.length * clamp(t - SECOND)).toLocaleString("en-US");
      const text = `${shown} samples${t >= RIGHT - 1e-6 ? ", all exact" : ""}`;
      fade(ctx, ramp(t, ...SWAP), (layer) => say(layer, 9, [text], { x: 96, y: 966, size: 76, align: "left" }));
    }
    stamp(ctx, t - RIGHT, { x: 1525, y: 940, passed: true, note: "Both models passed" });
    chapter(ctx, t, 3, "Reconstruct game audio without an emulator");
  },

  /** The start of the emulator that Opus 5.6 wrote, typed out. */
  write(ctx, t) {
    ctx.fillStyle = COLOR.quiet;
    ctx.font = `600 32px "${FONT.body}"`;
    ctx.fillText("The start of Opus 5.6's emulator, in Python", CARD.x + 48, CARD.y + 64);
    ctx.fillStyle = COLOR.ink;
    ctx.font = `400 32px "${FONT.mono}"`;
    ctx.textRendering = "optimizeSpeed"; // No ligatures: "==" stays two characters.
    let left = Math.floor(this.code.join("").length * ramp(t, OPEN + 0.2, SWAP[0] - 0.75));
    this.code.forEach((line, row) => {
      ctx.fillText(line.slice(0, Math.max(0, left)), CARD.x + 48, CARD.y + 126 + row * 48);
      left -= line.length;
    });
  },

  /** The wave, drawn as fast as it sounds. */
  play(ctx, t) {
    const k = clamp(t - SECOND);
    const [left, wide, middle] = [CARD.x + 48, CARD.width - 96, CARD.y + CARD.height[1] / 2];
    const step = wide / BARS;
    const window = this.samples.length / BARS;
    for (let i = 0; i < BARS; i++) {
      const sounded = k > 0 && i / BARS <= k;
      const part = this.samples.subarray(i * window, (i + 1) * window);
      const reach = sounded ? Math.max(6, (Math.max(...part) - Math.min(...part)) * 2.7) : 6;
      ctx.fillStyle = sounded ? COLOR.hot : "#d5dce6";
      ctx.beginPath();
      ctx.roundRect(left + i * step + 1, middle - reach / 2, step - 3, reach, 3);
      ctx.fill();
    }
    ctx.globalAlpha *= 1 - ramp(t, RIGHT, RIGHT + 0.2);
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(left + wide * k - 2, middle - 225, 4, 450);
  },
};
