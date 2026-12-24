// The players at work: one of them, then all of them.
import { BAR } from "../../timeline.js";
import { out, ramp } from "../../lib/ease.js";
import { footage, label, shade } from "../footage.js";
import { modelName, tell } from "../story.js";
import { COLOR, fade, say, small } from "../look.js";

const CREW = 2 * BAR;
const TOLD = BAR; // Seconds after which the plate tells how it went.
const GAP = 12;
const WIDE = (1920 - 2 * GAP) / 3;
const HIGH = (1080 - GAP) / 2;
const COUNT = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"];

export default {
  id: "play",
  hits: [[CREW, 0.35]],

  async load() {
    this.story = await tell();
    this.lead = await footage(this.story.lead.shot);
    this.crew = await Promise.all(this.story.runs.map((run) => footage(run.shot)));
  },
  need(t) {
    return t < CREW - 1e-6 ? this.lead.need(t) : Promise.all(this.crew.map((shot) => shot.need(t - CREW)));
  },

  draw(ctx, t) {
    const { runs, lead, goal } = this.story;
    if (t < CREW - 1e-6) {
      this.lead.draw(ctx, t);
      shade(ctx, "bottom", 0.5);
      say(ctx, t - 0.15, ["Agents *play it*"], { x: 72, y: 900, size: 150, align: "left" });
      small(ctx, t - 0.6, `The goal: ${goal[0].toLowerCase()}${goal.slice(1)}`, { size: 52, y: 1000 });
      label(ctx, t - 0.3, modelName(runs.find((run) => run.id === lead.run).model), { x: 1848, y: 1000, size: 52, align: "right", dot: COLOR.gold });
      return;
    }
    const s = t - CREW;
    ctx.fillStyle = COLOR.ink;
    ctx.fillRect(0, 0, 1920, 1080);
    this.crew.forEach((shot, i) => {
      const [x, y] = [(i % 3) * (WIDE + GAP), Math.floor(i / 3) * (HIGH + GAP)];
      fade(ctx, ramp(s, i * 0.05, i * 0.05 + 0.15), (layer) => {
        layer.translate(0, 40 * (1 - out(ramp(s, i * 0.05, i * 0.05 + 0.4))));
        shot.draw(layer, s, { x, y, width: WIDE, height: HIGH, dim: runs[i].made ? 0 : 0.6 * ramp(s, TOLD, TOLD + 0.25) });
        const name = modelName(runs[i].model);
        label(layer, 9, name, { x: x + 20, y: y + (i < 3 ? 62 : HIGH - 34), size: 44, dot: name.startsWith("Opus") ? COLOR.hot : COLOR.gold });
      });
    });
    // First how many set out, then how many got there. Whoever did not get there goes dark.
    const made = runs.filter((run) => run.made).length;
    fade(ctx, ramp(s, 0.45, 0.7), (layer) => {
      layer.fillStyle = "rgba(9, 10, 16, 0.9)";
      layer.beginPath();
      layer.roundRect(960 - 640, 540 - 105, 1280, 210, 50);
      layer.fill();
      const count = s < TOLD ? `${COUNT[runs.length]} agents, *one goal*` : `*${COUNT[made]} of ${COUNT[runs.length].toLowerCase()}* got there`;
      say(layer, s < TOLD ? s - 0.5 : s - TOLD + 0.05, [count], { x: 960, y: 580, size: 118 });
    });
  },
};
