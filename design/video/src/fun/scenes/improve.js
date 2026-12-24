// The feedback agent's first proposal, with the files that it names.
import { out, ramp } from "../../lib/ease.js";
import { footage, placeholder } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, FONT, card, fade, say, type, wrap } from "../look.js";

export default {
  id: "improve",

  async load() {
    this.story = await tell();
    this.shot = await footage(this.story.improvement.shot);
  },
  need(t) {
    return this.shot.need(t);
  },

  draw(ctx, t) {
    const { title, short, files } = this.story.improvement;
    this.shot.draw(ctx, t, { dim: 0.5 });
    say(ctx, t - 0.05, ["Another agent *proposes a change*"], { x: 960, y: 190, size: 96 });
    fade(ctx, ramp(t, 0.5, 0.75), (layer) => {
      layer.translate(0, 40 * (1 - out(ramp(t, 0.5, 1))));
      card(layer, 130, 280, 1660, 640, null, { radius: 40, fill: "rgba(16, 18, 27, 0.95)" });
      const text = short ?? title;
      const size = text.length > 70 ? 84 : 124;
      type(layer, t, wrap(layer, text, size, 1480), { x: 220, y: 440, size, from: 0.9, to: 3.5, leading: 1.15 });
      files.forEach((file, i) => {
        const s = t - 3.7 - i * 0.2;
        const k = ramp(s, 0, 0.2);
        if (k <= 0) return;
        layer.save();
        layer.globalAlpha *= k;
        layer.font = `700 54px "${FONT.mono}"`;
        const y = 848 - (files.length - 1 - i) * 92;
        layer.fillStyle = "#26304a";
        layer.beginPath();
        layer.roundRect(220, y - 58, layer.measureText(file).width + 56, 80, 18);
        layer.fill();
        layer.fillStyle = COLOR.code;
        layer.fillText(file, 248, y);
        layer.restore();
      });
    });
    if (this.story.improvement.placeholder) placeholder(ctx);
  },
};
