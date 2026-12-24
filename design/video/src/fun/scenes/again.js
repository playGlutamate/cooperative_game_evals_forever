// The same goal before and after the change. It shows what the two sessions hold and claims no more.
import { BAR } from "../../timeline.js";
import { out, ramp } from "../../lib/ease.js";
import { footage, label, placeholder } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, fade, say, small, wrap } from "../look.js";

const FACTS = BAR / 2;

export default {
  id: "again",

  async load() {
    this.story = await tell();
    const { before, after } = this.story.again;
    this.shots = await Promise.all([before, after].map((one) => footage(one.shot)));
  },
  need(t) {
    return Promise.all(this.shots.map((shot) => shot.need(t)));
  },

  draw(ctx, t) {
    const { before, after, title, note } = this.story.again;
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
    say(ctx, t - 0.02, title, { x: 960, y: 128, size: 100 });
    [[before, "Before"], [after, "After"]].forEach(([one, name], i) => {
      const s = t - i * FACTS;
      const x = 48 + i * 924;
      fade(ctx, ramp(s, 0, 0.2), (layer) => {
        layer.translate(0, 40 * (1 - out(ramp(s, 0, 0.4))));
        this.shots[i].draw(layer, t, { x, y: 196, width: 900, height: 540, radius: 28 });
        label(layer, 9, name, { x: x + 28, y: 276, size: 58, dot: i ? COLOR.win : COLOR.quiet });
        const lines = wrap(layer, one.words, 68, 880);
        say(layer, s - 0.25, lines, { x: x + 450, y: 838, size: 68, color: i ? COLOR.win : COLOR.text });
      });
    });
    if (note) small(ctx, t - 0.6, note, { x: 960, y: 1040, align: "center" });
    if (this.story.again.placeholder) placeholder(ctx);
  },
};
