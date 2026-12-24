// One prompt in a coding agent, and what the agent then does.
import { BEAT } from "../../timeline.js";
import { inOut, lerp, out, ramp } from "../../lib/ease.js";
import { MARK } from "../timeline.js";
import { footage } from "../footage.js";
import { COLOR, card, fade, say, small, type } from "../look.js";

const SENT = MARK.send - 7.5;
// The first words of the prompt in docs/is-it-fun.md. The film says that it goes on, and where it stands.
const PROMPT = ["Find out whether", "my game is fun."];
const SHOWN = [PROMPT[0], `${PROMPT[1]} …`];
const STEPS = ["Reads your game", "Sets a goal to play for", "Sends in the players"];

export default {
  id: "prompt",
  hits: [[SENT, 0.3]],

  async load() {
    this.world = await footage("prompt_world");
    const guide = await (await fetch("/docs/is-it-fun.md")).text();
    if (!guide.includes(PROMPT.join(" "))) throw new Error("docs/is-it-fun.md has another prompt");
  },
  need(t) {
    return this.world.need(t);
  },

  draw(ctx, t) {
    this.world.draw(ctx, t, { dim: lerp(0.62, 0.45, ramp(t, SENT, SENT + 0.6)) });
    const go = inOut(ramp(t, SENT, SENT + 0.45));
    say(ctx, t - 0.05, ["One prompt in *your coding agent*"], { x: 960, y: 210, size: 88, leave: SENT - 0.05 });
    fade(ctx, ramp(t, 0.1, 0.35), (layer) => {
      const scale = lerp(1, 0.62, go);
      layer.translate(960, lerp(580, 236, go));
      layer.scale(scale, scale);
      card(layer, -760, -270, 1520, 540, null, { radius: 40, fill: "rgba(16, 18, 27, 0.94)", edge: go > 0 ? COLOR.gold : COLOR.edge });
      type(layer, t, SHOWN, { x: -680, y: -84, size: 150, from: 0.3, to: 3.3, until: SENT });
      small(layer, t - 0.5, "Full prompt: docs/is-it-fun.md", { x: -680, y: 220, size: 64 });
    });
    STEPS.forEach((text, i) => {
      const s = t - SENT - 0.35 - i * BEAT;
      const k = ramp(s, 0, 0.2);
      if (k <= 0) return;
      const y = 590 + i * 150;
      ctx.save();
      ctx.globalAlpha *= k;
      ctx.translate(0, 30 * (1 - out(k)));
      ctx.fillStyle = COLOR.win;
      ctx.beginPath();
      ctx.arc(490, y - 32, 44, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = COLOR.ink;
      ctx.lineWidth = 11;
      ctx.lineCap = ctx.lineJoin = "round";
      ctx.beginPath();
      for (const [dx, dy] of [[-19, 0], [-5, 15], [20, -15]]) ctx.lineTo(490 + dx, y - 32 + dy);
      ctx.stroke();
      say(ctx, 9, [text], { x: 580, y, size: 100, align: "left" });
      ctx.restore();
    });
  },
};
