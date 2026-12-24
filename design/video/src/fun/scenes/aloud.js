// Taste mode: the player says what it feels while it plays. The words are its own.
import { MARK, FUN } from "../timeline.js";
import { footage, label, shade } from "../footage.js";
import { modelName, tell } from "../story.js";
import { COLOR, say, wrap } from "../look.js";

const SECOND = MARK.second - FUN.SCENES.find((scene) => scene.id === "aloud").start;

export default {
  id: "aloud",

  async load() {
    this.story = await tell();
    this.shots = await Promise.all(this.story.aloud.map((one) => footage(one.shot)));
  },
  at: (t) => (t < SECOND - 1e-6 ? [0, t] : [1, t - SECOND]),
  need(t) {
    const [i, s] = this.at(t);
    return this.shots[i].need(s);
  },

  draw(ctx, t) {
    const [i, s] = this.at(t);
    const { run, quote, good } = this.story.aloud[i];
    this.shots[i].draw(ctx, s);
    shade(ctx, "left", 0.82, 0.88);
    say(ctx, i ? 9 : t - 0.05, ["In taste mode, they *think aloud*"], { x: 72, y: 128, size: 72, align: "left", stagger: 0.04 });
    const size = quote.length > 90 ? 82 : 98;
    const lines = wrap(ctx, `“${quote.replace(/"([^"]*)"/g, "\u2018$1\u2019")}”`, size, 1120);
    say(ctx, s - (i ? 0.05 : 0.35), lines, { x: 72, y: 540 - ((lines.length - 1) * size * 1.18) / 2 + size * 0.3, size, align: "left", leading: 1.18, stagger: 0.03 });
    label(ctx, s - 0.1, modelName(this.story.runs.find((one) => one.id === run).model), { x: 72, y: 996, size: 52, dot: good ? COLOR.win : "#ff7a59" });
  },
};
