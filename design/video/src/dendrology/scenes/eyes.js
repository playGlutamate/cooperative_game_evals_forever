import { chapter, stamp } from "../../lib/chapter.js";
import { lerp, out, ramp } from "../../lib/ease.js";
import { COLOR } from "../../lib/theme.js";
import { backdrop, card, fade, measure, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { pace, run, rush, screen } from "../game.js";

const at = (beat) => beat * BEAT;
const IN = 0.95;
const TOP = 268;
const WIDTH = 816;
const PIXEL = WIDTH / 240;
const CHOOSE = at(4.25);
const TURN = at(5);
const HIT = at(7);
const RUSH = at(8);
const LOST = at(9);
const WON = at(10);

export default {
  id: "eyes",

  async load() {
    const [haiku, opus] = await Promise.all([run("images_haiku"), run("images_opus")]);
    // Both wait at the same warning. Turn 3 then plays side by side, so that Gold Leaves lands on both at once.
    this.sides = [
      {
        ...haiku, x: 108, name: "Haiku 5.5", choice: "It attacks", end: LOST, passed: false, turns: 9,
        reel: pace([
          [CHOOSE, haiku.at(10, -1)], [TURN, haiku.at(13, 0)], [TURN + 0.15, haiku.at(13, 56)], [HIT, haiku.at(13, 240)],
          [RUSH - 0.001, haiku.at(13, 285)], ...rush(haiku, [3, 8], [RUSH, LOST - 0.1], 5), [LOST - 0.1, haiku.at(36, 190)],
          [LOST, haiku.at(36, 215)], [LOST + 0.4, haiku.at(36, 330)],
        ]),
        loss: haiku.views[13].pine.vigor - haiku.views[14].pine.vigor,
      },
      {
        ...opus, x: 996, name: "Opus 5.6", choice: "It takes root to block", end: WON, passed: true, turns: 13,
        reel: pace([
          [CHOOSE, opus.at(16, -1)], [CHOOSE + 0.2, opus.at(17, -1)], [TURN, opus.at(17, 0)], [TURN + 0.2, opus.at(17, 30)],
          [HIT, opus.at(17, 276)], [RUSH - 0.001, opus.at(17, 300)], ...rush(opus, [3, 12], [RUSH, WON - 0.15], 9),
          [WON - 0.15, opus.at(43, 250)], [WON, opus.at(43, 295)], [WON + 0.4, opus.at(43, 390)],
        ]),
        loss: opus.views[17].pine.vigor - opus.views[18].pine.vigor,
      },
    ];
    for (const side of this.sides) await side.need(at(12), side.reel);
  },

  draw(ctx, t) {
    backdrop(ctx, t);
    fade(ctx, ramp(t, IN, IN + 0.25), (all) => {
      for (const side of this.sides) this.side(all, t, side);
    });
    say(ctx, t - IN, ["Real replays, one attempt per model"], { x: 1824, y: 88, size: 30, align: "right", color: COLOR.quiet, stagger: 0.03 });
    say(ctx, t - IN - 0.15, ["Same turn, *same warning*: a big hit is next"], { y: 930, size: 64, stagger: 0.04, leave: CHOOSE - IN - 0.25 });
    for (const { x, choice, end, passed, turns } of this.sides) {
      say(ctx, t - CHOOSE, [choice], { x: x - 4, y: 930, size: 60, align: "left", leave: RUSH - CHOOSE });
      stamp(ctx, t - end, { x: x + WIDTH / 2, y: 920, passed, note: `${passed ? "Won" : "Lost"} in ${turns} turns` });
    }
    chapter(ctx, t, 2, "Playtesting from screenshots");
  },

  side(ctx, t, side) {
    const { x, name, turns, loss, reel } = side;
    const frame = reel(t);
    // While a step still plays, its turn is the one before it. Once the menu is back, the next turn has begun.
    const taken = side.taken(frame);
    const resting = frame >= side.starts[taken] - 2;
    const turn = Math.min(turns, side.views[resting ? taken : taken - 1].turn + 1);
    say(ctx, 9, [name], { x: x - 4, y: 234, size: 44, align: "left" });
    say(ctx, 9, [`Turn ${turn}`], { x: x + WIDTH, y: 234, size: 38, align: "right", color: COLOR.quiet, weight: 500 });
    screen(ctx, side.picture(reel, t), x, TOP, WIDTH);

    // The game's own warning, marked once.
    const mark = ramp(t, IN + 0.35, IN + 0.6) * (1 - ramp(t, CHOOSE - 0.1, CHOOSE + 0.1));
    if (mark > 0) {
      ctx.save();
      ctx.globalAlpha *= mark;
      ctx.strokeStyle = COLOR.hot;
      ctx.lineWidth = 9;
      ctx.beginPath();
      ctx.roundRect(x + 9 * PIXEL, TOP - 6, 80 * PIXEL, 20 * PIXEL, 18);
      ctx.stroke();
      ctx.restore();
    }

    const since = t - HIT;
    if (since < 0 || t > RUSH + 0.15) return;
    const text = `\u2212${loss}`;
    const width = measure(ctx, text, 88) + 60;
    ctx.save();
    ctx.globalAlpha *= ramp(since, 0, 0.12) * (1 - ramp(t, RUSH, RUSH + 0.15));
    ctx.translate(0, lerp(24, 0, out(ramp(since, 0, 0.4))));
    const [left, top] = [x + WIDTH - width - 30, TOP + 116];
    card(ctx, left, top, width, 112, null, { radius: 30 });
    say(ctx, 9, [text], { x: left + width / 2, y: top + 86, size: 88, color: loss > 40 ? COLOR.fail : COLOR.win });
    ctx.restore();
  },
};
