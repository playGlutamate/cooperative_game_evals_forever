// The opening type and the end card that this film took from the Carrot Count Sheep trailer's second cut.
import { drawLoop, slab } from "./logo.js";
import { COLOR, FONT } from "./theme.js";
import { HEIGHT, WIDTH } from "../../timeline.js";

const COLUMN = 560;
const GREY = "#4a4c58";
const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];

export default {
  /** Lines of type down the left, as wide as the column unless `most` caps their size. */
  column(ctx, lines, top) {
    let y = top;
    for (const [text, fill, side, most = 210] of lines) {
      ctx.font = `100px "${FONT.display}"`;
      const size = Math.min(most, (100 * COLUMN) / ctx.measureText(text).width);
      const width = (ctx.measureText(text).width * size) / 100;
      y += size * 0.72;
      slab(ctx, text, 96, y, width, { fill, side, align: "left" });
      y += 46 + size * 0.07;
    }
  },

  /** The game's own checkered field, at night. */
  field(ctx) {
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
    ctx.fillStyle = "rgba(58, 122, 62, 0.07)";
    for (let y = 0; y < 9; y++) for (let x = y % 2; x < 16; x += 2) ctx.fillRect(x * 120, y * 120, 120, 120);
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
