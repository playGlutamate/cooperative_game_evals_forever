import { chapter } from "../../lib/chapter.js";
import { arrive, backdrop, caption } from "../../lib/cursor.js";
import { inOut, lerp, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { pace, run, screen } from "../game.js";

const at = (beat) => beat * BEAT;
const CARD = { width: 372, height: 420, y: 336 };
const SIDES = [48, 1500];
const SCREEN = { x: 480, y: 190, width: 960 };
const REVEAL = at(4);
const PLAY = at(5);
const FIRST = at(7);
const WINS = at(8);
const SWAP = at(9);
const AGAIN = at(10.5);
const SECOND = at(12);

/** What the winner's and the loser's cards say, `[ginkgo, pine]`, read from the recorded messages. */
const choices = (one, step) => {
  const names = ["", "SCRAPE", "FAN LEAF", "STINKY SEED", "GOLD LEAVES", "ROOT"];
  const cursor = one.views[step].menu.cursor;
  return [names[one.actions.slice(0, step + 1).findLast((a) => a.name === "choose").args.choice], cursor.toUpperCase()];
};

export default {
  id: "duel",
  hits: [[FIRST, 0.5], [SECOND, 0.5]],

  async load() {
    const [one, two] = await Promise.all([run("duel_opus_pine"), run("duel_opus_ginkgo")]);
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
    await one.need(at(14), this.matches[0].reel);
    await two.need(at(14), this.matches[1].reel);
  },

  draw(ctx, t) {
    backdrop(ctx, 960, 500);
    const swap = inOut(ramp(t, SWAP, SWAP + 0.4));
    const second = t >= SWAP + 0.2;
    const match = this.matches[second ? 1 : 0];
    ctx.save();
    arrive(ctx, t, 0.7);
    screen(ctx, match.picture(match.reel, t), SCREEN.x, SCREEN.y, SCREEN.width, {
      dim: 0.9 * Math.sin(Math.PI * ramp(t, SWAP, SWAP + 0.4)),
    });
    const won = [t >= SECOND - 1e-6, t >= WINS - 1e-6 && t < SWAP];
    ["GINKGO", "PINE"].forEach((tree, i) => this.card(ctx, t, SIDES[i], tree, match.cards[i], match.open, won[i]));
    // The game waits at "Both sides choose in secret." until the cards turn, so its menu gives nothing away.
    // The trees stay where the game draws them. The models change seats.
    for (const [name, from] of [["HAIKU 5.5", 0], ["OPUS 5.6", 1]]) {
      const x = lerp(SIDES[from], SIDES[1 - from], swap) + CARD.width / 2;
      caption(ctx, [[name, COLOR.paper]], x, 262 - 60 * Math.sin(Math.PI * swap) * (from ? 1 : -1), 54, { align: "center" });
    }
    ctx.fillStyle = "#a9adba";
    ctx.font = `400 30px "${FONT.body}"`;
    ctx.textAlign = "center";
    ctx.fillText("Real replays of the last turns. One match each way round. You see both sides here. The players never could.", 960, 1040);
    ctx.restore();
    this.say(ctx, t);
    chapter(ctx, t, 6, "HEAD TO HEAD");
  },

  say(ctx, t) {
    const lines = [
      [0.75, [["BOTH CHOOSE ", COLOR.paper], ["IN SECRET.", COLOR.gold]]],
      [PLAY, [["THE NEEDLE ", COLOR.paper], ["STRIKES FIRST.", COLOR.gold]]],
      [WINS, [["OPUS 5.6 ", COLOR.paper], ["WINS.", COLOR.win]]],
      [SWAP, [["THEN THEY ", COLOR.paper], ["SWAP TREES.", COLOR.gold]]],
      [SECOND, [["OPUS 5.6 ", COLOR.paper], ["WINS BOTH.", COLOR.win]]],
    ];
    const now = lines.findLast(([from]) => t >= from - 1e-6);
    if (!now) return;
    ctx.save();
    arrive(ctx, t, now[0] - 0.03);
    caption(ctx, now[1], 960, 968, 100, { align: "center" });
    ctx.restore();
  },

  /** A choice, face down until both are in. */
  card(ctx, t, x, tree, choice, open, won) {
    const { width, height, y } = CARD;
    const flip = ramp(t, open - 0.08, open + 0.08);
    const face = flip >= 0.5;
    ctx.save();
    ctx.translate(x + width / 2, y + height / 2);
    caption(ctx, [[tree, tree === "PINE" ? "#c9f5e6" : COLOR.gold]], 0, -height / 2 - 24, 34, { align: "center" });
    ctx.scale(Math.max(0.03, Math.abs(Math.cos(Math.PI * flip))), 1);
    ctx.fillStyle = face ? COLOR.paper : "#1c2230";
    ctx.strokeStyle = won ? COLOR.win : face ? COLOR.paper : "#4a5270";
    ctx.lineWidth = won ? 16 : 8;
    ctx.beginPath();
    ctx.roundRect(-width / 2, -height / 2, width, height, 26);
    ctx.fill();
    ctx.stroke();
    ctx.textAlign = "center";
    if (!face) {
      ctx.fillStyle = "#6d789e";
      ctx.font = `220px "${FONT.display}"`;
      ctx.fillText("?", 0, 80);
    } else {
      const words = choice.split(" ");
      ctx.fillStyle = COLOR.ink;
      words.forEach((word, i) => {
        ctx.font = `100px "${FONT.display}"`;
        const size = Math.min(92, (100 * (width - 60)) / ctx.measureText(word).width);
        ctx.font = `${size}px "${FONT.display}"`;
        ctx.fillText(word, 0, 26 + (i - (words.length - 1) / 2) * 100);
      });
    }
    ctx.restore();
  },
};
