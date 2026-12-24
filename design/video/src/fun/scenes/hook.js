// A real game, and the question that a finished run does not answer.
import { BAR } from "../../timeline.js";
import { footage, shade } from "../footage.js";
import { COLOR, say, small } from "../look.js";

const WORM = BAR;
const ASK = 2 * BAR;

export default {
  id: "hook",
  hits: [[ASK, 0.35]],

  async load() {
    [this.island, this.worm, this.quiet] = await Promise.all(["hook_island", "hook_worm", "hook_quiet"].map(footage));
  },

  at(t) {
    if (t < WORM - 1e-6) return [this.island, t];
    if (t < ASK - 1e-6) return [this.worm, t - WORM];
    return [this.quiet, t - ASK];
  },

  async need(t) {
    const [shot, s] = this.at(t);
    await shot.need(s);
  },

  draw(ctx, t) {
    const [shot, s] = this.at(t);
    shot.draw(ctx, s);
    if (t < ASK - 1e-6) {
      shade(ctx, "bottom", 0.5);
      say(ctx, t - 0.25, ["Agents can finish your game."], { x: 72, y: 926, size: 124, align: "left" });
      small(ctx, t - 0.6, "Deeproot, played by our bot");
      return;
    }
    shade(ctx, "right", 0.75, 0.7);
    say(ctx, s - 0.05, ["But is it", "*fun?*"], { x: 1000, y: 480, size: 190, align: "left", stagger: 0.09, accent: COLOR.gold });
  },
};
