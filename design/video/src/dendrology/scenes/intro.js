import { image } from "../../lib/assets.js";
import { out, ramp } from "../../lib/ease.js";
import { slab } from "../../lib/logo.js";
import { COLOR, FONT } from "../../lib/theme.js";
import hook from "../../scenes/hook.js";
import { BAR, BEAT, HEIGHT, WIDTH } from "../../timeline.js";
import { SPRITES, TASKS, pace, rom, run, screen, sprite } from "../game.js";

const PLAYTEST = 2 * BEAT;
const FACES = BAR;
const NAMES = [4.5, 5.5].map((beat) => beat * BEAT);
const CARD = 2 * BAR;
const SEVEN = CARD + BEAT / 2;
const GREY = "#4a4c58";
const EMBER = "#7d1f04";
const BARK = "#6b4a00";
const NEEDLE = "#0f5a4c";

export default {
  id: "intro",
  hits: [[PLAYTEST, 0.3], [NAMES[0], 0.3], [NAMES[1], 0.3]],

  async load() {
    this.opus = await run("images_opus");
    // Turn 4: Opus 5.6 lands its first Pinecone.
    this.reel = pace([[0, 128], [0.76, 186], [0.86, 243], [PLAYTEST, 247], [1.5, 275], [FACES, 287]].map(([time, frame]) => [time, this.opus.at(20, frame)]));
    await this.opus.need(FACES, this.reel);
    this.first = await image(`${TASKS}/extract_first_frame/task/verifier/first_frame.png`);
    const bytes = await rom();
    this.pine = sprite(bytes, SPRITES[0]);
    this.ginkgo = sprite(bytes, SPRITES[2]);
  },

  draw(ctx, t) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    if (t < FACES - 1e-6) this.announce(ctx, t);
    else if (t < CARD - 1e-6) this.meet(ctx, t);
    else this.ask(ctx, t);
  },

  announce(ctx, t) {
    screen(ctx, this.opus.picture(this.reel, t), 692, 140, 1200);
    if (t < PLAYTEST - 1e-6)
      hook.column(ctx, [["OPEN", COLOR.paper, GREY], ["SOURCE.", COLOR.paper, GREY], ["FOR ALL", COLOR.hot, EMBER], ["GAMERS.", COLOR.hot, EMBER]], 240);
    else hook.column(ctx, [["AGENTS", COLOR.paper, GREY, 88], ["PLAYTEST", COLOR.hot, EMBER], ["YOUR", COLOR.paper, GREY, 88], ["GAMES.", COLOR.paper, GREY, 88]], 325);
  },

  /** The two trees, nose to nose. The Ginkgo is mirrored here so that they face each other. */
  meet(ctx, t) {
    const k = out(ramp(t, FACES, FACES + 0.35));
    const side = (from, to, colours) => {
      const light = ctx.createLinearGradient(0, 0, 0, HEIGHT);
      light.addColorStop(0, colours[0]);
      light.addColorStop(1, colours[1]);
      ctx.fillStyle = light;
      ctx.beginPath();
      for (const point of [[from[0], 0], [to[0], 0], [to[1], HEIGHT], [from[1], HEIGHT]]) ctx.lineTo(...point);
      ctx.fill();
    };
    side([0, 0], [1040, 880], ["#8a6a10", "#3a2a06"]);
    side([1040, 880], [WIDTH, WIDTH], ["#17806b", "#07302a"]);
    ctx.strokeStyle = COLOR.ink;
    ctx.lineWidth = 22;
    ctx.beginPath();
    ctx.moveTo(1040, -20);
    ctx.lineTo(880, HEIGHT + 20);
    ctx.stroke();

    ctx.imageSmoothingEnabled = false;
    const size = 768;
    ctx.save();
    ctx.translate(480 - 700 * (1 - k), 420);
    ctx.scale(-1, 1);
    ctx.drawImage(this.ginkgo, -size / 2, -size / 2, size, size);
    ctx.restore();
    ctx.drawImage(this.pine, 1420 + 700 * (1 - k) - size / 2, 420 - size / 2, size, size);

    const name = (text, latin, at, x, width, fill, edge) => {
      const show = out(ramp(t, at - 0.03, at + 0.12));
      if (show <= 0) return;
      ctx.save();
      ctx.globalAlpha = show;
      slab(ctx, text, x, 920 + 30 * (1 - show), width, { fill, side: edge });
      ctx.fillStyle = COLOR.paper;
      ctx.font = `700 52px "${FONT.body}"`;
      ctx.textAlign = "center";
      ctx.fillText(latin, x, 1004);
      ctx.restore();
    };
    name("GINKGO", "Ginkgo biloba", NAMES[0], 440, 600, COLOR.gold, BARK);
    name("EASTERN WHITE PINE", "Pinus strobus", NAMES[1], 1400, 880, "#c9f5e6", NEEDLE);
  },

  /** The game steps back to its first picture: the one ROM that all seven challenges share. */
  ask(ctx, t) {
    screen(ctx, this.first, 80, 300, 720);
    slab(ctx, "ONE ROM.", 880, 400, 780, { side: GREY, align: "left" });
    const k = out(ramp(t, SEVEN - 0.02, SEVEN + 0.12));
    if (k <= 0) return;
    ctx.globalAlpha = k;
    slab(ctx, "7 UNIQUE", 880, 620 + 30 * (1 - k), 944, { fill: COLOR.hot, side: EMBER, align: "left" });
    slab(ctx, "CHALLENGES.", 880, 790 + 30 * (1 - k), 944, { fill: COLOR.hot, side: EMBER, align: "left" });
  },
};
