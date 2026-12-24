// The question goes to the viewer, with the command and the address. The tree blooms behind it.
import { drawLoop } from "../../lib/logo.js";
import { out, ramp } from "../../lib/ease.js";
import { footage, shade } from "../footage.js";
import { COLOR, FONT, card, fade, say, type } from "../look.js";

const REPO = ["github.com/playGlutamate/", "cooperative_game_evals_forever"];
const TYPED = [2.09, 2.99];

export default {
  id: "end",
  hits: [[0, 0.4]],

  async load() {
    this.bloom = await footage("end_bloom");
  },
  need(t) {
    return this.bloom.need(t);
  },

  draw(ctx, t, env) {
    this.bloom.draw(ctx, t);
    shade(ctx, "left", 0.85, 0.92);
    ctx.save();
    ctx.translate(262, 170);
    drawLoop(ctx, { sprites: env.sprites, spin: 0.02 + t * 0.06, built: out(ramp(t, 0, 0.4)), rx: 190, ry: 92, width: 30, size: 66 });
    ctx.restore();
    say(ctx, t - 0.1, ["Is your game", "*fun?*"], { x: 72, y: 420, size: 170, align: "left", leading: 1.05 });
    fade(ctx, ramp(t, 0.5, 0.8), (layer) => {
      card(layer, 72, 690, 860, 130, null, { radius: 28, fill: "rgba(16, 18, 27, 0.95)", edge: COLOR.hot });
      layer.fillStyle = COLOR.hot;
      layer.font = `700 72px "${FONT.mono}"`;
      layer.fillText("$", 112, 780);
      type(layer, t, ["playtester fun"], { x: 192, y: 780, size: 72, from: TYPED[0], to: TYPED[1], until: 99, mono: true });
    });
    fade(ctx, ramp(t, 0.3, 0.6), (layer) => {
      layer.fillStyle = COLOR.text;
      layer.textAlign = "left";
      layer.font = `700 50px "${FONT.mono}"`;
      REPO.forEach((line, i) => layer.fillText(line, 72, 922 + i * 72));
    });
  },
};
