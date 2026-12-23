import { chapter, stamp } from "../../lib/chapter.js";
import { inOut, lerp, ramp } from "../../lib/ease.js";
import { COLOR } from "../../lib/theme.js";
import { backdrop, card, fade, measure, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { pace, run, screen } from "../game.js";

const at = (beat) => beat * BEAT;
const IN = 1.05;
const CARD = { width: 336, height: 330, y: 340 };
const SIDES = [96, 1488];
const SCREEN = { x: 480, y: 210, width: 960 };
const REVEAL = at(4.5);
const PLAY = at(5.25);
const FIRST = at(7);
const WINS = at(7.75);
const SWAP = at(9);
const AGAIN = at(10.25);
const SECOND = at(11.75);

/** What the two sides chose in a step, `[ginkgo, pine]`, read from the recorded actions. */
const choices = (one, step) => {
  const names = ["", "Scrape", "Fan Leaf", "Stinky Seed", "Gold Leaves", "ROOT"];
  return [names[one.actions.slice(0, step + 1).findLast((a) => a.name === "choose").args.choice], one.views[step].menu.cursor];
};

export default {
  id: "duel",

  async load() {
    const [one, two] = await Promise.all([run("duel_opus_pine"), run("duel_opus_ginkgo")]);
    // The game waits at "Both sides choose in secret." until the cards turn, so its menu gives nothing away.
    this.matches = [
      {
        ...one, cards: choices(one, 29), open: REVEAL,
        reel: pace([[REVEAL, one.at(26, -1)], [REVEAL + 0.12, one.at(29, -1)], [PLAY, one.at(29, 8)], [FIRST, one.at(29, 172)], [WINS, one.at(29, 226)], [SWAP, one.at(29, 260)]]),
      },
      {
        ...two, cards: choices(two, 30), open: AGAIN,
        reel: pace([[AGAIN, two.at(28, -1)], [AGAIN + 0.12, two.at(30, 8)], [SECOND, two.at(30, 134)], [at(13), two.at(30, 226)]]),
      },
    ];
    for (const match of this.matches) await match.need(at(14), match.reel);
  },

  draw(ctx, t) {
    backdrop(ctx, t);
    const swap = inOut(ramp(t, SWAP, SWAP + 0.45));
    const match = this.matches[t >= SWAP + 0.22 ? 1 : 0];
    const won = [t >= SECOND - 1e-6, t >= WINS - 1e-6 && t < SWAP];
    fade(ctx, ramp(t, IN, IN + 0.25), (all) => {
      screen(all, match.picture(match.reel, t), SCREEN.x, SCREEN.y, SCREEN.width, {
        dim: 0.9 * Math.sin(Math.PI * ramp(t, SWAP, SWAP + 0.45)),
      });
      ["Ginkgo", "Eastern white pine"].forEach((tree, i) => this.choice(all, t, SIDES[i], tree, match.cards[i], match.open, won[i]));
      // The trees stay where the game draws them. The models change seats, passing above and below each other.
      for (const [name, from] of [["Haiku 5.5", 0], ["Opus 5.6", 1]]) {
        const x = lerp(SIDES[from], SIDES[1 - from], swap) + CARD.width / 2;
        all.save();
        all.globalAlpha *= 1 - Math.sin(Math.PI * swap);
        say(all, 9, [name], { x, y: 260, size: 48 });
        all.restore();
      }
    });
    say(ctx, t - IN, ["Real replays of the last turns, one match each way round"], { x: 1824, y: 88, size: 30, align: "right", color: COLOR.quiet, stagger: 0.02 });
    say(ctx, t - IN, ["You see both sides. The players could not."], { x: 1824, y: 130, size: 30, align: "right", color: COLOR.quiet, stagger: 0.02 });
    const line = (from, to, text) => say(ctx, t - from, [text], { y: 978, size: 64, stagger: 0.05, leave: to - from - 0.2 });
    line(IN + 0.15, PLAY, "Both agents choose *in secret*");
    line(PLAY, WINS, "Pine Needle strikes *first*");
    line(SWAP, SECOND, "Then they *swap trees*");
    if (t < SWAP) stamp(ctx, t - WINS, { x: 960, y: 960, passed: true, note: "Opus 5.6 wins match 1" });
    stamp(ctx, t - SECOND, { x: 960, y: 960, passed: true, note: "Opus 5.6 wins both matches" });
    chapter(ctx, t, 6, "Head-to-head battles");
  },

  /** A choice, face down until both are in. */
  choice(ctx, t, x, tree, choice, open, won) {
    const { width, height, y } = CARD;
    const flip = ramp(t, open - 0.1, open + 0.1);
    say(ctx, 9, [tree], { x: x + width / 2, y: 312, size: 32, color: COLOR.quiet, weight: 500 });
    ctx.save();
    ctx.translate(x + width / 2, 0);
    ctx.scale(Math.max(0.03, Math.abs(Math.cos(Math.PI * flip))), 1);
    card(ctx, -width / 2, y, width, height, null, { fill: flip < 0.5 ? "#dfe8f3" : "#fff" });
    if (won) {
      ctx.strokeStyle = COLOR.win;
      ctx.lineWidth = 8;
      ctx.beginPath();
      ctx.roundRect(-width / 2 + 4, y + 4, width - 8, height - 8, 24);
      ctx.stroke();
    }
    if (flip < 0.5) say(ctx, 9, ["?"], { x: 0, y: y + 218, size: 150, color: "#93a5bd" });
    else {
      const words = choice.split(" ");
      const size = Math.min(76, ...words.map((word) => (76 * (width - 56)) / measure(ctx, word, 76)));
      say(ctx, 9, words, { x: 0, y: y + height / 2 + size * 0.34 - ((words.length - 1) * size * 1.16) / 2, size });
    }
    ctx.restore();
  },
};
