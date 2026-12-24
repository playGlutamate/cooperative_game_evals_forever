// The same goal before and after the change. It shows what the two sessions hold and claims no more.
import { BAR } from "../../timeline.js";
import { out, ramp } from "../../lib/ease.js";
import { footage, label } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, fade, say, small, wrap } from "../look.js";

const FACTS = BAR / 2;
const COUNTED = 1.5 * BAR; // Then the quotes give way to how many got there.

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
    const { before, after, title, made, runs } = this.story.again;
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
        const color = i ? COLOR.win : COLOR.text;
        if (t < COUNTED) say(layer, s - 0.25, wrap(layer, `“${one.quote}”`, 68, 880), { x: x + 450, y: 860, size: 68, color });
        else say(layer, t - COUNTED + 0.05 - i * 0.2, [`${made[i]} of ${runs.length}`], { x: x + 450, y: 880, size: 150, color });
      });
    });
    const note = t < COUNTED ? "Opus 5.6 both times. The same world, the same goal." : "got the stone pick. Only six runs before, six after.";
    small(ctx, t < COUNTED ? t - 0.6 : t - COUNTED, note, { x: 960, y: 1000, size: 52, align: "center" });
  },
};
