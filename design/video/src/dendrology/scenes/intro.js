// What this is, in three steps: the evals and the game's name, the ROM file and a real turn on it, and the seven challenges.
import { image } from "../../lib/assets.js";
import { inOut, lerp, out, ramp } from "../../lib/ease.js";
import { drawLockup } from "../../lib/logo.js";
import { BEAT } from "../../timeline.js";
import { SPRITES, TASKS, firstSecond, lettering, pace, rom, run, screen, sprite } from "../game.js";
import { backdrop, card, COLOR, fade, FONT, say } from "../look.js";

const FILE = 5 * BEAT;
const PLAY = 6.5 * BEAT;
const TURNS = 7 * BEAT;
const SEVEN = 10 * BEAT;
const FILL = SEVEN + 0.3;
const STEP = 0.07;

const RIM = 12;
// The one card that carries the scene: the title, then the file, then the game.
const TITLE = { x: 984, y: 250, width: 840, height: 580 };
const PAPER = { x: 1134, y: 200, width: 540, height: 620 };
const GAME = { x: 864, y: 184, width: 960, height: 640 };
const GRID = { x: 96, y: 262, gap: 32, width: 408, row: 376 };
const PICTURE = { width: GRID.width - 2 * RIM, height: ((GRID.width - 2 * RIM) * 2) / 3 };
const LABELS = ["Blind play", "Screenshots", "Game audio", "First screen", "Sprites", "Head-to-head", "ROM patch", "Yours"];
const PATCHED = `${TASKS}/patch_turbosmak/rollouts/claude-opus-5-6/20261223T074158Z-patch_turbosmak-claude-opus-5-6/frames/0006.png`;

const mix = (a, b, k) => Object.fromEntries(Object.keys(a).map((key) => [key, lerp(a[key], b[key], k)]));
const slot = (i) => ({ x: GRID.x + (i % 4) * (GRID.width + GRID.gap) + RIM, y: GRID.y + Math.floor(i / 4) * GRID.row + RIM, ...PICTURE });

export default {
  id: "intro",

  async load() {
    this.opus = await run("images_opus");
    // Turn 4 of a rollout: Ginkgo scrapes, and Opus 5.6 answers with its first Pinecone. The jump skips a still picture.
    const marks = [[PLAY, -14], [PLAY + 0.4, 0], [PLAY + 0.62, 58], [PLAY + 0.7, 98], [PLAY + 0.8, 145], [PLAY + 1.02, 192], [PLAY + 1.021, 238], [PLAY + 1.25, 268], [PLAY + 1.4, 278]];
    this.reel = pace(marks.map(([time, frame]) => [time, this.opus.at(20, frame)]));
    await this.opus.need(SEVEN, this.reel);
    const bytes = await rom();
    this.name = lettering(bytes, "Dendrology");
    this.four = SPRITES.map((place) => sprite(bytes, place));
    [this.pine, , this.ginkgo] = this.four;
    this.size = `${bytes.length / 1024} KB`;
    this.hex = Array.from({ length: 13 }, (_, row) =>
      Array.from(bytes.subarray(SPRITES[0].tiles + 1056 + row * 8, SPRITES[0].tiles + 1064 + row * 8), (byte) => byte.toString(16).padStart(2, "0")).join(" "));
    this.wave = await firstSecond();
    this.peak = this.wave.reduce((most, v) => Math.max(most, Math.abs(v)), 0);
    this.first = await image(`${TASKS}/extract_first_frame/task/verifier/first_frame.png`);
    this.patched = await image(PATCHED);
    // Part of the state that Opus 5.6 was given before its first move. "..." stands for the fields that are left out.
    const { announces, vigor, sap } = (await run("state_opus")).views[0].ginkgo;
    this.data = [
      '"ginkgo": {', `  "vigor": ${vigor}, ...`, `  "sap": ${sap}, ...`, '  "announces": {',
      `    "kind": "${announces.kind}",`, `    "move": "${announces.move}"`, "  }", "}",
    ];
  },

  draw(ctx, t) {
    backdrop(ctx);
    fade(ctx, 1 - ramp(t, FILE - 0.15, FILE + 0.05), (layer) => this.evals(layer, t));
    fade(ctx, ramp(t, FILE, FILE + 0.1) * (1 - ramp(t, SEVEN - 0.15, SEVEN + 0.05)), (layer) => this.what(layer, t));
    if (t < SEVEN - 1e-6) this.carrier(ctx, t);
    else this.seven(ctx, t);
    fade(ctx, 1 - ramp(t, SEVEN - 0.15, SEVEN + 0.05), (layer) => drawLockup(layer, 84, 96));
  },

  /** The repository, with "open source" said right under its own name and well away from the game's. */
  evals(ctx, t) {
    say(ctx, t + 0.1, ["Open source", "playtest", "framework", "*for all gamers*"], { x: 92, y: 430, size: 92, align: "left", accent: COLOR.hot, stagger: 0.05, leading: 1.217 });
  },

  what(ctx, t) {
    say(ctx, t - FILE, ["An original", "Game Boy", "Advance ROM"], { x: 96, y: 400, size: 100, align: "left", stagger: 0.05 });
    say(ctx, t - TURNS, ["*Turn-based battles*"], { x: 96, y: 780, size: 76, align: "left" });
  },

  /** Title card, file and running game are one card that changes shape. */
  carrier(ctx, t) {
    const toFile = inOut(ramp(t, FILE - 0.1, FILE + 0.3));
    const toGame = inOut(ramp(t, PLAY - 0.2, PLAY + 0.2));
    const box = mix(mix(TITLE, PAPER, toFile), GAME, toGame);
    const rise = out(ramp(t, 0.1, 0.6));
    fade(ctx, ramp(t, 0.1, 0.35), (layer) => {
      layer.translate(0, 40 * (1 - rise));
      const { x, y, width, height } = box;
      card(layer, x - RIM, y - RIM, width + 2 * RIM, height + 2 * RIM, () => {
        fade(layer, 1 - ramp(t, FILE - 0.1, FILE + 0.08), (inner) => this.title(inner, box));
        fade(layer, ramp(t, FILE + 0.08, FILE + 0.28) * (1 - ramp(t, PLAY - 0.2, PLAY)), (inner) => this.bytes(inner, box));
      }, { radius: 24, fill: COLOR.shelf });
      fade(layer, ramp(t, PLAY - 0.05, PLAY + 0.15), (inner) => screen(inner, this.opus.picture(this.reel, t), x, y, width));
    });
    // The file's name is on the file, and then under the game it runs. It fades between the two, so it never crosses the edge.
    const caption = (alpha, { x, width }, y) => fade(ctx, alpha, (layer) => {
      layer.textAlign = "center";
      layer.fillStyle = COLOR.text;
      layer.font = `600 44px "${FONT.display}"`;
      layer.fillText("dendrology_battle.gba", x + width / 2, y);
      layer.fillStyle = COLOR.quiet;
      layer.font = `600 36px "${FONT.display}"`;
      layer.fillText(`One file, ${this.size}`, x + width / 2, y + 51);
    });
    caption(ramp(t, FILE + 0.1, FILE + 0.3) * (1 - ramp(t, PLAY - 0.2, PLAY - 0.08)), box, 740);
    caption(ramp(t, PLAY + 0.08, PLAY + 0.25) * (1 - ramp(t, SEVEN - 0.15, SEVEN)), GAME, 908);
  },

  title(ctx, { x, y, width }) {
    ctx.imageSmoothingEnabled = false;
    const middle = x + width / 2;
    ctx.save();
    ctx.translate(middle - 190, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(this.ginkgo, -160, y + 20, 320, 320);
    ctx.restore();
    ctx.drawImage(this.pine, middle + 30, y + 20, 320, 320);
    const scale = 11;
    ctx.drawImage(this.name, middle - (this.name.width * scale) / 2, y + 377, this.name.width * scale, this.name.height * scale);
  },

  bytes(ctx, { x, y, width }) {
    ctx.font = `700 30px "${FONT.mono}"`;
    ctx.textAlign = "center";
    ctx.fillStyle = COLOR.code;
    this.hex.slice(0, 11).forEach((row, i) => ctx.fillText(row, x + width / 2, y + 50 + i * 39));
  },

  /** The running game steps back to be one of eight cards: seven challenges, and a place for the next. */
  seven(ctx, t) {
    say(ctx, t - SEVEN, ["*7+* unique challenges for agents"], { y: 168, size: 104, accent: COLOR.hot, stagger: 0.05 });
    LABELS.forEach((label, i) => {
      const start = FILL + (i > 1 ? i - 1 : i) * STEP;
      const box = i === 1 ? mix(GAME, slot(1), inOut(ramp(t, SEVEN, SEVEN + 0.4))) : slot(i);
      fade(ctx, i === 1 ? 1 : ramp(t, start, start + 0.2), (layer) => {
        if (i !== 1) layer.translate(0, 30 * (1 - out(ramp(t, start, start + 0.4))));
        this.glimpse(layer, i, box);
      });
      const under = slot(i);
      say(ctx, t - start - 0.05, [i === 7 ? `*${label}*` : label], { x: under.x + under.width / 2, y: under.y + under.height + 62, size: 38 });
    });
  },

  /** One card of the seven, with something real from that challenge on it. The eighth is empty. */
  glimpse(ctx, i, { x, y, width, height }) {
    if (i === 3) {
      // The first screen on its way in, a line at a time.
      const lines = 92;
      screen(ctx, this.first, x, y, width);
      ctx.fillStyle = COLOR.panel;
      ctx.fillRect(x, y + (height * lines) / 160, width, height * (1 - lines / 160));
      ctx.fillStyle = COLOR.hot;
      ctx.fillRect(x, y + (height * lines) / 160, width, 5);
      return;
    }
    const picture = { 1: this.opus.picture(this.reel, SEVEN), 6: this.patched }[i];
    if (picture) return screen(ctx, picture, x, y, width);
    const [cx, cy] = [x + width / 2, y + height / 2];
    card(ctx, x - RIM, y - RIM, width + 2 * RIM, height + 2 * RIM, () => {
      ctx.imageSmoothingEnabled = false;
      if (i === 0) {
        ctx.font = `700 26px "${FONT.mono}"`;
        ctx.fillStyle = COLOR.text;
        this.data.forEach((line, row) => ctx.fillText(line, x + 32, y + 30 + row * 30));
      } else if (i === 2) {
        // The loudest and the quietest sample of each slice of the game's first second.
        const bars = 48;
        const each = this.wave.length / bars;
        ctx.fillStyle = COLOR.hot;
        for (let bar = 0; bar < bars; bar++) {
          const loud = this.wave.subarray(bar * each, (bar + 1) * each).reduce((most, v) => Math.max(most, Math.abs(v)), 0);
          const tall = Math.max(6, (loud / this.peak) * height * 0.8);
          ctx.fillRect(x + 12 + (bar * (width - 24)) / bars, cy - tall / 2, 5, tall);
        }
      } else if (i === 4) {
        this.four.forEach((art, n) => ctx.drawImage(art, cx + (n % 2 ? 24 : -152), cy + (n > 1 ? 0 : -128), 128, 128));
      } else if (i === 5) {
        ctx.save();
        ctx.translate(cx - 106, cy);
        ctx.scale(-1, 1);
        ctx.drawImage(this.ginkgo, -96, -96, 192, 192);
        ctx.restore();
        ctx.drawImage(this.pine, cx - 2, cy - 96, 192, 192);
      } else {
        ctx.fillStyle = COLOR.hot;
        ctx.beginPath();
        ctx.roundRect(cx - 50, cy - 8, 100, 16, 8);
        ctx.roundRect(cx - 8, cy - 50, 16, 100, 8);
        ctx.fill();
      }
    }, { radius: 24, fill: i === 4 || i === 5 ? COLOR.shelf : COLOR.panel });
  },
};
