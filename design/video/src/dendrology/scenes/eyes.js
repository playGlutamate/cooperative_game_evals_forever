import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { clamp, lerp, outBack, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { pace, run, rush, screen } from "../game.js";

const at = (beat) => beat * BEAT;
const TOP = 236;
const WIDTH = 864;
const PIXEL = WIDTH / 240;
const CHOOSE = at(3.5);
const TURN = at(4.75);
const HIT = at(7);
const RUSH = at(8);
const LOST = at(9);
const WON = at(10);

export default {
  id: "eyes",
  hits: [[HIT, 0.5], [LOST, 0.4], [WON, 0.4]],

  async load() {
    const [haiku, opus] = await Promise.all([run("images_haiku"), run("images_opus")]);
    // Both wait at the same warning. Turn 3 then plays side by side, so that Gold Leaves lands on both at once.
    this.sides = [
      {
        ...haiku, x: 72, name: "HAIKU 5.5", choice: ["IT ", "ATTACKS."], end: LOST, passed: false, turns: 9,
        reel: pace([
          [CHOOSE, haiku.at(10, -1)], [TURN, haiku.at(13, 0)], [TURN + 0.15, haiku.at(13, 56)], [HIT, haiku.at(13, 240)],
          [RUSH - 0.001, haiku.at(13, 285)], ...rush(haiku, [3, 8], [RUSH, LOST - 0.1], 5), [LOST - 0.1, haiku.at(36, 190)], [LOST, haiku.at(36, 215)], [LOST + 0.4, haiku.at(36, 330)],
        ]),
        loss: haiku.views[13].pine.vigor - haiku.views[14].pine.vigor,
      },
      {
        ...opus, x: 984, name: "OPUS 5.6", choice: ["IT ", "TAKES ROOT."], end: WON, passed: true, turns: 13,
        reel: pace([
          [CHOOSE, opus.at(16, -1)], [CHOOSE + 0.2, opus.at(17, -1)], [TURN, opus.at(17, 0)], [TURN + 0.2, opus.at(17, 30)],
          [HIT, opus.at(17, 276)], [RUSH - 0.001, opus.at(17, 300)], ...rush(opus, [3, 12], [RUSH, WON - 0.15], 9), [WON - 0.15, opus.at(43, 250)], [WON, opus.at(43, 295)], [WON + 0.4, opus.at(43, 390)],
        ]),
        loss: opus.views[17].pine.vigor - opus.views[18].pine.vigor,
      },
    ];
    for (const side of this.sides) await side.need(at(12), side.reel);
  },

  draw(ctx, t) {
    backdrop(ctx, 960, 540);
    ctx.save();
    arrive(ctx, t, 0.7);
    for (const side of this.sides) this.side(ctx, t, side);
    ctx.fillStyle = "#a9adba";
    ctx.font = `400 30px "${FONT.body}"`;
    ctx.textAlign = "right";
    ctx.fillText("Real replays from screenshots. One attempt per model.", 1848, 116);
    ctx.restore();
    if (t < CHOOSE - 1e-6) {
      ctx.save();
      arrive(ctx, t, 0.75);
      caption(ctx, [["SAME TURN. ", COLOR.paper], ["SAME WARNING.", COLOR.fail]], 960, 960, 96, { align: "center" });
      ctx.restore();
    }
    chapter(ctx, t, 2, "PLAY BY EYE");
  },

  side(ctx, t, side) {
    const { x, name, choice, end, passed, turns, loss, reel } = side;
    const over = t >= end - 1e-6;
    caption(ctx, [[name, COLOR.paper]], x, 208, 48);
    const frame = reel(t);
    // While a step still plays, its turn is the one before it. Once the menu is back, the next turn has begun.
    const taken = side.taken(frame);
    const resting = frame >= side.starts[taken] - 2;
    const turn = Math.min(turns, side.views[resting ? taken : taken - 1].turn + 1);
    caption(ctx, [["TURN ", COLOR.paper], [`${turn}`, COLOR.hot]], x + WIDTH, 208, 48, { align: "right" });
    screen(ctx, side.picture(reel, t), x, TOP, WIDTH, { edge: over ? (passed ? COLOR.win : COLOR.fail) : undefined });
    // Two pulses round the game's own warning.
    if (t >= 0.8 && t < CHOOSE) {
      const k = ((t - 0.8) / (CHOOSE - 0.8)) * 2 % 1;
      const grow = 34 * k;
      ctx.save();
      ctx.globalAlpha = 1 - k;
      ctx.strokeStyle = COLOR.fail;
      ctx.lineWidth = 12;
      ctx.beginPath();
      ctx.roundRect(x + 12 * PIXEL - grow, TOP - grow, 75 * PIXEL + 2 * grow, 17 * PIXEL + 2 * grow, 12 + grow / 2);
      ctx.stroke();
      ctx.restore();
    }

    if (t >= CHOOSE - 1e-6 && t < RUSH) {
      ctx.save();
      arrive(ctx, t, CHOOSE);
      caption(ctx, [[choice[0], COLOR.paper], [choice[1], COLOR.gold]], x, 960, 84);
      ctx.restore();
    }
    const since = t - HIT;
    if (since >= 0 && t < RUSH + 0.1) {
      const pop = lerp(1.7, 1, outBack(ramp(since, 0, 0.16)));
      ctx.save();
      ctx.translate(x + 170 * PIXEL, TOP + 58 * PIXEL);
      ctx.scale(pop, pop);
      ctx.globalAlpha = 1 - ramp(t, RUSH, RUSH + 0.1);
      caption(ctx, [[`-${loss}`, loss > 40 ? COLOR.fail : COLOR.win]], 0, 40, clamp(loss * 3, 130, 210), { align: "center" });
      ctx.restore();
    }
    stamp(ctx, t - end, { x: x + WIDTH / 2, y: 920, passed, note: `${passed ? "WON" : "LOST"} IN ${turns} TURNS`, scale: 0.86 });
  },
};
