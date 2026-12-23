import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { inOut, out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { check, pace, run, rush, screen, transcript } from "../game.js";

const at = (beat) => beat * BEAT;
const PANEL = { x: 96, y: 232, width: 830, height: 640 };
const VIEW = { x: 992, y: 262, width: 840 };
const WARNED = at(3);
const THINK = at(4);
const ROOT = at(5);
const HIT = at(7);
const WON = at(8);
const QUOTE = "This is what ROOT was for...";

/** The part of the state that decides the turn. A line with "..." stands for the fields that are left out. */
const lines = ({ turn, pine, ginkgo, status }) => [
  ["{ ", status === "playing" ? ["turn", turn] : ["status", status], ", ..."],
  ["  ", ["pine"], ": {"],
  ["    ", ["vigor", pine.vigor], ", ..."],
  ["    ", ["root_ready", pine.root_ready], ","],
  ["    ", ["projected_loss", pine.projected_loss, "loss"], ", ..."],
  ["  ", ["ginkgo"], ": {"],
  ["    ", ["vigor", ginkgo.vigor], ", ..."],
  ["    ", ["announces"], ": {"],
  ["      ", ["kind", ginkgo.announces?.kind ?? null, "kind"], ","],
  ["      ", ["move", ginkgo.announces?.move ?? null, "kind"], " ..."],
];

export default {
  id: "blind",
  hits: [[HIT, 0.35], [WON, 0.4]],

  async load() {
    this.opus = await run("state_opus");
    const { at: frame, frames } = this.opus;
    this.reel = pace([
      [0, frame(17, -1)], [ROOT - 0.001, frame(17, -1)], [ROOT, frame(18, -1)], [ROOT + 0.12, frame(18, 0)],
      [HIT, frame(18, 274)], [HIT + 0.12, frame(18, 300)], ...rush(this.opus, [4, 13], [HIT + 0.121, WON - 0.01], 5),
      [WON, frame(48, 200)], [WON + 0.5, frames.length - 1],
    ]);
    await this.opus.need(at(10), this.reel);
    const said = await transcript("play_with_state/rollouts/claude-opus-5-6", "20261223T071136Z-play_with_state-claude-opus-5-6");
    check(QUOTE, said.map((entry) => (entry.role === "assistant" && entry.text) || "").join("\n"));
  },

  draw(ctx, t) {
    backdrop(ctx, 1400, 540);
    const frame = this.reel(t);
    const over = t >= WON - 1e-6;
    const view = this.opus.views[over ? this.opus.views.length - 1 : this.opus.taken(frame) - (t >= ROOT + 0.12 && t < HIT ? 1 : 0)];
    ctx.save();
    arrive(ctx, t, 0.72);
    this.data(ctx, t, view, over);
    ctx.save();
    ctx.globalAlpha *= 1 - 0.4 * (1 - out(ramp(t, ROOT, ROOT + 0.2)));
    caption(ctx, [["THE SCREEN IT NEVER SEES", COLOR.paper]], VIEW.x, 222, 40);
    ctx.restore();
    screen(ctx, this.opus.picture((time) => this.reel(time), t), VIEW.x, VIEW.y, VIEW.width, {
      edge: over ? COLOR.win : undefined,
      dim: 0.72 * (1 - inOut(ramp(t, ROOT, ROOT + 0.2))),
    });
    ctx.restore();
    if (t < THINK - 1e-6) {
      ctx.save();
      arrive(ctx, t, 0.8);
      caption(ctx, [["NO PICTURE. ", COLOR.paper], ["JUST DATA.", COLOR.gold]], 96, 1000, 92);
      ctx.restore();
    } else if (!over) {
      ctx.save();
      arrive(ctx, t, THINK);
      ctx.fillStyle = COLOR.paper;
      ctx.font = `700 88px "${FONT.body}"`;
      ctx.fillText(`\u201c${QUOTE}\u201d`, 96, 984);
      caption(ctx, [["CLAUDE OPUS 5.6", COLOR.gold]], 1824, 1000, 44, { align: "right" });
      ctx.restore();
    } else caption(ctx, [["IT NEVER SAW ", COLOR.paper], ["ITS OWN WIN.", COLOR.gold]], 96, 1000, 92);
    stamp(ctx, t - WON, { x: 511, y: 560, passed: true, note: "WON IN 14 TURNS", scale: 1.05 });
    chapter(ctx, t, 1, "PLAY IT BLIND");
  },

  data(ctx, t, view, over) {
    const { x, y, width, height } = PANEL;
    caption(ctx, [["WHAT CLAUDE OPUS 5.6 SEES", COLOR.paper]], x, 222, 40);
    ctx.fillStyle = "#151821";
    ctx.strokeStyle = over ? COLOR.win : "#39415a";
    ctx.lineWidth = 8;
    ctx.beginPath();
    ctx.roundRect(x, y + 18, width, height - 40, 18);
    ctx.fill();
    ctx.stroke();
    ctx.save();
    ctx.globalAlpha *= over ? 0.3 : 1;
    ctx.font = `700 41px "${FONT.mono}"`;
    const cell = ctx.measureText("0").width;
    const alarm = t >= WARNED && t < HIT;
    const pulse = Math.exp(-Math.max(0, t - WARNED) / 0.15);
    lines(view).forEach((parts, row) => {
      let left = x + 36;
      const line = y + 88 + row * 56;
      const put = (text, colour) => {
        ctx.fillStyle = colour;
        ctx.fillText(text, left, line);
        left += cell * text.length;
      };
      for (const part of parts) {
        if (typeof part === "string") {
          put(part, "#7d8496");
          continue;
        }
        const [key, value, role] = part;
        const hot = alarm && ((role === "kind" && value) || role === "loss");
        const text = JSON.stringify(value);
        if (hot) {
          const calm = role === "loss" && value < 30;
          ctx.fillStyle = calm ? COLOR.win : COLOR.fail;
          ctx.beginPath();
          const grow = calm ? 0 : 8 * pulse;
          ctx.roundRect(left - 10 - grow, line - 41 - grow, cell * (key.length + text.length + 4) + 20 + 2 * grow, 54 + 2 * grow, 10);
          ctx.fill();
        }
        put(`"${key}"`, hot ? COLOR.ink : "#8fd0ff");
        if (value === undefined) continue;
        put(": ", hot ? COLOR.ink : "#7d8496");
        put(text, hot ? COLOR.ink : typeof value === "number" ? COLOR.gold : COLOR.paper);
      }
    });
    ctx.restore();
  },
};
