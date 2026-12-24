// Another agent reads the session, and the moments light up where they happened.
import { BAR } from "../../timeline.js";
import { lerp, out, outBack, ramp } from "../../lib/ease.js";
import { LIGHTS, MARK } from "../timeline.js";
import { footage, shade } from "../footage.js";
import { tell } from "../story.js";
import { COLOR, capital, fade, say, small, toneOf } from "../look.js";

const START = MARK.lights - 29.0625;
const STEP = BAR / 2;
const LINE = { x: 130, y: 880, width: 1660 };

export default {
  id: "judge",
  hits: Array.from({ length: LIGHTS }, (_, i) => [START + i * STEP, 0.28]),

  async load() {
    this.story = await tell();
    this.shots = await Promise.all(this.story.judge.lights.map((one) => footage(one.shot)));
  },
  /** Which moment is on: -1 before the first. The last one stays. */
  at: (t) => Math.min(LIGHTS - 1, Math.floor((t - START) / STEP + 1e-6)),
  need(t) {
    const i = Math.max(0, this.at(t));
    return this.shots[i].need(t < START ? 0 : t - START - i * STEP);
  },

  draw(ctx, t) {
    const { lights, actions } = this.story.judge;
    const i = this.at(t);
    const s = t - START - Math.max(0, i) * STEP;
    this.shots[Math.max(0, i)].draw(ctx, t < START ? 0 : s, { dim: i < 0 ? 0.6 : 0.08, zoom: i < 0 ? 1.06 : lerp(1.06, 1, out(ramp(s, 0, 0.5))) });
    shade(ctx, "bottom", 0.55, 0.95);
    say(ctx, t - 0.05, ["A judge finds the moments", "that *made them feel*"], { x: 960, y: 420, size: 122, leave: START - 0.22 });
    this.line(ctx, t, i, lights, actions);
    if (i >= 0) {
      const { emotion } = lights[i];
      fade(ctx, ramp(s, 0, 0.08), (layer) => {
        const land = lerp(1.12, 1, outBack(ramp(s, 0, 0.2)));
        layer.translate(960, 700);
        layer.scale(land, land);
        layer.shadowColor = "rgba(0, 0, 0, 0.75)";
        layer.shadowBlur = 40;
        say(layer, 9, [capital(emotion)], { x: 0, y: 40, size: 210, color: toneOf(emotion) });
      });
    }
    small(ctx, t - 0.7, "What a model says about itself is not a measure of fun.", { x: 960, y: 1030, align: "center" });
  },

  line(ctx, t, now, lights, actions) {
    const k = out(ramp(t, 0.5, 1.6));
    ctx.save();
    ctx.lineCap = "round";
    ctx.strokeStyle = "rgba(255, 255, 255, 0.35)";
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.moveTo(LINE.x, LINE.y);
    ctx.lineTo(LINE.x + LINE.width * k, LINE.y);
    if (k > 0) ctx.stroke();
    lights.forEach(({ emotion, action }, i) => {
      if (i > now) return;
      const s = t - START - i * STEP;
      const x = LINE.x + (LINE.width * action) / actions;
      const size = lerp(0, i === now && s < STEP ? 34 : 27, outBack(ramp(s, 0, 0.22)));
      ctx.fillStyle = toneOf(emotion);
      ctx.globalAlpha = 0.35 * (1 - ramp(s, 0, 0.7));
      ctx.beginPath();
      ctx.arc(x, LINE.y, 30 + 130 * out(ramp(s, 0, 0.7)), 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.arc(x, LINE.y, Math.max(0, size), 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = COLOR.ink;
      ctx.lineWidth = 6;
      ctx.stroke();
    });
    ctx.restore();
  },
};
