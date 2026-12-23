import { chapter, stamp } from "../../lib/chapter.js";
import { inOut, out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { backdrop, card, fade, quote, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { check, pace, run, rush, screen, transcript } from "../game.js";

const at = (beat) => beat * BEAT;
const IN = 1.05;
const PANEL = { x: 96, y: 256, width: 840, height: 560 };
const VIEW = { x: 996, y: 268, width: 816 };
const WARNED = at(3.75);
const THINK = at(5.75);
const ROOT = at(7);
const LANDED = at(8.5) + 0.2;
const HIT = at(8.5);
const WON = at(10);
const QUOTE = "This is what ROOT was for...";
const KEY = "#2a62a6";
const SOFT = "#8b95a5";

/** The part of the state that decides the turn. "..." stands for the fields that are left out. */
const lines = ({ turn, pine, ginkgo, status }) => [
  ["{ ", status === "playing" ? ["turn", turn] : ["status", status], ", ..."],
  ["  ", ["pine"], ": {"],
  ["    ", ["vigor", pine.vigor], ", ..."],
  ["    ", ["projected_loss", pine.projected_loss, "loss"], ", ..."],
  ["  ", ["ginkgo"], ": {"],
  ["    ", ["vigor", ginkgo.vigor], ", ..."],
  ["    ", ["announces"], ": {"],
  ["      ", ["kind", ginkgo.announces?.kind ?? null, "kind"], ","],
  ["      ", ["move", ginkgo.announces?.move ?? null, "kind"], " ..."],
];

export default {
  id: "blind",

  async load() {
    this.opus = await run("state_opus");
    const { at: frame, frames } = this.opus;
    this.reel = pace([
      [0, frame(17, -1)], [ROOT - 0.001, frame(17, -1)], [ROOT, frame(18, -1)], [ROOT + 0.12, frame(18, 0)],
      [HIT, frame(18, 274)], [HIT + 0.2, frame(18, 305)], ...rush(this.opus, [4, 13], [HIT + 0.201, WON - 0.01], 5),
      [WON, frame(48, 200)], [WON + 0.5, frames.length - 1],
    ]);
    await this.opus.need(at(12), this.reel);
    const said = await transcript("play_with_state/rollouts/claude-opus-5-6", "20261223T071136Z-play_with_state-claude-opus-5-6");
    check(QUOTE, said.map((entry) => (entry.role === "assistant" && entry.text) || "").join("\n"));
  },

  draw(ctx, t) {
    backdrop(ctx, t);
    const over = t >= WON - 1e-6;
    // While the blow is still falling, the agent's data is the state it chose in.
    const steps = this.opus.taken(this.reel(t)) - (t >= ROOT + 0.12 && t < LANDED ? 1 : 0);
    const view = this.opus.views[over ? this.opus.views.length - 1 : steps];
    fade(ctx, ramp(t, IN, IN + 0.25), (all) => {
      this.data(all, t, view);
      screen(all, this.opus.picture((time) => this.reel(time), t), VIEW.x, VIEW.y, VIEW.width, {
        dim: 0.78 * (1 - inOut(ramp(t, ROOT, ROOT + 0.3))),
      });
      say(all, 9, ["What Opus 5.6 gets"], { x: PANEL.x + 8, y: 230, size: 32, align: "left", color: COLOR.quiet });
      say(all, 9, ["The screen, which it never sees"], { x: VIEW.x - 4, y: 230, size: 32, align: "left", color: COLOR.quiet });
    });
    say(ctx, t - IN - 0.2, ["No rules, *no picture*"], { x: 96, y: 930, size: 64, align: "left", stagger: 0.04, leave: THINK - IN - 0.4 });
    fade(ctx, 1 - ramp(t, HIT, HIT + 0.2), (all) =>
      quote(all, t - THINK, { x: 96, y: 846, width: 840, label: "Opus 5.6 picks ROOT, the block", text: QUOTE, size: 46 }));
    stamp(ctx, t - WON, { x: 960, y: 930, passed: true, note: "Won in 14 turns" });
    chapter(ctx, t, 1, "Blind playtesting from data alone");
  },

  data(ctx, t, view) {
    const { x, y, width, height } = PANEL;
    card(ctx, x, y, width, height, () => {
      ctx.font = `700 40px "${FONT.mono}"`;
      const cell = ctx.measureText("0").width;
      const alarm = out(ramp(t, WARNED, WARNED + 0.25)) * (1 - ramp(t, HIT, LANDED));
      lines(view).forEach((parts, row) => {
        let left = x + 40;
        const line = y + 74 + row * 57;
        const put = (text, colour) => {
          ctx.fillStyle = colour;
          ctx.fillText(text, left, line);
          left += cell * text.length;
        };
        for (const part of parts) {
          if (typeof part === "string") {
            put(part, SOFT);
            continue;
          }
          const [key, value, role] = part;
          const text = JSON.stringify(value);
          if (alarm > 0 && (role === "loss" || (role === "kind" && value))) {
            ctx.save();
            ctx.globalAlpha *= 0.2 * alarm;
            ctx.fillStyle = role === "loss" && value < 30 ? COLOR.win : COLOR.fail;
            ctx.beginPath();
            ctx.roundRect(left - 12, line - 40, cell * (key.length + text.length + 4) + 24, 54, 14);
            ctx.fill();
            ctx.restore();
          }
          put(`"${key}"`, KEY);
          if (value === undefined) continue;
          put(": ", SOFT);
          put(text, COLOR.ink);
        }
      });
    });
  },
};
