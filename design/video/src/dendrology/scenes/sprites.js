import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { SPRITES, rom, sprite } from "../game.js";

const FROM = 0.7;
const RIGHT = 4 * BEAT;
const SCALE = 6;
const TILE = 8 * SCALE;
const SIZE = 8 * TILE;
const TOP = 210;

/** When tile `i` of sprite `n` becomes picture. */
const turn = (n, i) => FROM + (RIGHT - 0.12 - FROM) * ((i + n * 20) / 124);

export default {
  id: "sprites",
  hits: [[RIGHT, 0.4]],

  async load() {
    const bytes = await rom();
    this.sprites = SPRITES.map((one) => ({ ...one, art: sprite(bytes, one), bytes: bytes.subarray(one.tiles, one.tiles + 2048) }));
  },

  /** Each 8x8 tile shows its first byte in the ROM until its turn comes to become picture. */
  draw(ctx, t) {
    backdrop(ctx, 960, 420);
    const done = t >= RIGHT - 1e-6;
    this.sprites.forEach(({ name, tiles, art, bytes }, n) => {
      const x = 120 + n * (SIZE + 48);
      ctx.fillStyle = "#1c212c";
      ctx.strokeStyle = done ? COLOR.win : "#39415a";
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.roundRect(x - 12, TOP - 12, SIZE + 24, SIZE + 24, 18);
      ctx.fill();
      ctx.stroke();
      ctx.imageSmoothingEnabled = false;
      ctx.textAlign = "center";
      for (let i = 0; i < 64; i++) {
        const [column, row] = [i % 8, i >> 3];
        const [left, top] = [x + column * TILE, TOP + row * TILE];
        if (t >= turn(n, i)) {
          ctx.drawImage(art, column * 8, row * 8, 8, 8, left, top, TILE, TILE);
          continue;
        }
        ctx.fillStyle = "#8fd0ff";
        ctx.font = `700 26px "${FONT.mono}"`;
        ctx.fillText(bytes[i * 32 + 14].toString(16).padStart(2, "0"), left + TILE / 2, top + 33);
      }
      ctx.textAlign = "left";
      caption(ctx, [[name, COLOR.paper]], x, TOP + SIZE + 72, 38);
      ctx.fillStyle = "#a9adba";
      ctx.font = `700 34px "${FONT.mono}"`;
      ctx.fillText(`ROM 0x${tiles.toString(16)}`, x, TOP + SIZE + 120);
    });
    ctx.save();
    arrive(ctx, t, 0.75);
    const whole = this.sprites.filter((_, n) => t >= turn(n, 63)).length;
    caption(ctx, [[`${whole} OF 4 `, done ? COLOR.win : COLOR.hot], [done ? "EXACT." : "SPRITES", COLOR.paper]], 120, 910, 120);
    ctx.restore();
    stamp(ctx, t - RIGHT, { x: 1440, y: 880, passed: true, note: "BOTH MODELS", scale: 0.95 });
    chapter(ctx, t, 5, "DIG OUT THE SPRITES");
  },
};
