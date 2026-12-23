import { chapter, stamp } from "../../lib/chapter.js";
import { lerp, out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { backdrop, card, fade, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { SPRITES, rom, sprite } from "../game.js";
import { DENDROLOGY } from "../timeline.js";

const { start: START } = DENDROLOGY.SCENES.find((scene) => scene.id === "sprites");
const OPEN = 1.05;
const TURN = 1.5;
const RIGHT = 5.5 * BEAT;
const SCALE = 6;
const TILE = 8 * SCALE;
const SIZE = 8 * TILE;
const TOP = 342;
const NAMES = ["Pine, front", "Pine, back", "Ginkgo, front", "Ginkgo, back"];

/** When tile `i` of sprite `n` becomes picture. */
const turn = (n, i) => lerp(TURN, RIGHT - 0.1, (i + n * 20) / 123);

export default {
  id: "sprites",

  async load() {
    const bytes = await rom();
    this.sprites = SPRITES.map((one) => ({ ...one, art: sprite(bytes, one), bytes: bytes.subarray(one.tiles, one.tiles + 2048) }));
  },

  draw(ctx, t) {
    backdrop(ctx, START + t);
    this.sprites.forEach((one, n) => {
      const start = OPEN + n * 0.05;
      fade(ctx, ramp(t, start, start + 0.25), (layer) => {
        layer.translate(0, 40 * (1 - out(ramp(t, start, start + 0.5))));
        this.show(layer, t, one, n);
      });
    });
    say(ctx, t - OPEN, ["The ROM's own bytes *become pictures*"], { x: 96, y: 280, size: 76, align: "left", stagger: 0.04 });
    const whole = this.sprites.filter((_, n) => t >= turn(n, 63)).length;
    const text = `${whole} of 4 sprites${t >= RIGHT - 1e-6 ? ", all exact" : ""}`;
    fade(ctx, ramp(t, OPEN + 0.2, OPEN + 0.45), (layer) => say(layer, 9, [text], { x: 96, y: 966, size: 76, align: "left" }));
    stamp(ctx, t - RIGHT, { x: 1525, y: 940, passed: true, note: "Both models passed" });
    chapter(ctx, t, 5, "Extract game sprites without an emulator");
  },

  /** Each 8x8 tile shows one of its bytes in the ROM until its turn comes to become picture. */
  show(ctx, t, { tiles, art, bytes }, n) {
    const x = 108 + n * (SIZE + 56);
    card(ctx, x - 12, TOP - 12, SIZE + 24, SIZE + 24, null, { radius: 24 });
    ctx.fillStyle = "#d9e8f6";
    ctx.fillRect(x, TOP, SIZE, SIZE);
    ctx.imageSmoothingEnabled = false;
    ctx.textAlign = "center";
    ctx.font = `400 26px "${FONT.mono}"`;
    for (let i = 0; i < 64; i++) {
      const [column, row] = [i % 8, i >> 3];
      const [left, top] = [x + column * TILE, TOP + row * TILE];
      if (t >= turn(n, i)) {
        ctx.drawImage(art, column * 8, row * 8, 8, 8, left, top, TILE, TILE);
        continue;
      }
      const byte = bytes[i * 32 + 14];
      ctx.fillStyle = byte ? COLOR.ink : "#8fa3ba";
      ctx.fillText(byte.toString(16).padStart(2, "0"), left + TILE / 2, top + 33);
    }
    ctx.textAlign = "left";
    ctx.fillStyle = COLOR.ink;
    ctx.font = `600 42px "${FONT.display}"`;
    ctx.fillText(NAMES[n], x, TOP + SIZE + 64);
    ctx.fillStyle = COLOR.quiet;
    ctx.font = `500 32px "${FONT.body}"`;
    ctx.fillText(`ROM address 0x${tiles.toString(16)}`, x, TOP + SIZE + 108);
  },
};
