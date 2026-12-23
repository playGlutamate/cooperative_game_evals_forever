import { arrive, caption } from "../../lib/cursor.js";
import { ramp } from "../../lib/ease.js";
import { drawLogo, slab } from "../../lib/logo.js";
import { COLOR, FONT } from "../../lib/theme.js";
import finale from "../../scenes/finale.js";
import { BEAT } from "../../timeline.js";
import { check, pace, run, screen, transcript } from "../game.js";

const FUN = 2 * BEAT;
const NOT = 5 * BEAT;
const CALL = 8 * BEAT;
const VIEW = { x: 1000, y: 330, width: 840 };
const NOTES = [
  { lines: ["\u201c...blocking the big hit", "and then answering", "with Pinecone", "felt great\u201d"], by: "OPUS 5.6" },
  { lines: ["\u201cMoves that were", "unaffordable", "looked selectable.\u201d"], by: "HAIKU 5.5" },
];

export default {
  id: "outro",

  async load() {
    const [opus, haiku] = await Promise.all([run("images_opus"), run("images_haiku")]);
    // What each note is about: ROOT, then Pinecone; and the greyed-out Pinecone that Haiku 5.5 pressed A on.
    this.reels = [
      { ...opus, reel: pace([[FUN, opus.at(17, 262)], [FUN + 0.45, opus.at(17, 330)], [FUN + 0.46, opus.at(20, 236)], [NOT, opus.at(20, 287)]]) },
      { ...haiku, reel: pace([[NOT, haiku.at(1, 0)], [NOT + 0.35, haiku.at(2, 0)], [CALL, haiku.at(3, -1)]]) },
    ];
    for (const one of this.reels) await one.need(CALL, one.reel);
    const runs = ["claude-opus-5-6", "claude-haiku-5-5"];
    for (const [i, model] of runs.entries()) {
      const said = await transcript(`play_from_images/rollouts/${model}`, `20261223T071136Z-play_from_images-${model}`);
      check(NOTES[i].lines.join(" ").replace(/[\u201c\u201d]/g, ""), said.at(-1).text);
    }
  },

  draw(ctx, t, env) {
    finale.field(ctx);
    const spin = 0.02 + t * 0.09;
    if (t < FUN - 1e-6) drawLogo(ctx, { x: 960, y: 542, progress: ramp(t, -0.1, 0.36), sprites: env.sprites, spin });
    else if (t < CALL - 1e-6) this.note(ctx, t);
    // The end card of the Carrot trailer, so that both films ask for the same thing in the same words.
    else finale.call(ctx, env, spin);
  },

  note(ctx, t) {
    const second = t >= NOT - 1e-6;
    const { lines, by } = NOTES[second ? 1 : 0];
    const one = this.reels[second ? 1 : 0];
    if (second) slab(ctx, "AND WHAT WASN'T.", 96, 210, 1300, { align: "left", side: "#4a4c58" });
    else slab(ctx, "THEY TELL YOU WHAT WAS FUN.", 96, 210, 1728, { align: "left", fill: COLOR.hot, side: "#7d1f04" });
    screen(ctx, one.picture(one.reel, t), VIEW.x, VIEW.y, VIEW.width);
    ctx.save();
    arrive(ctx, t, (second ? NOT : FUN) + 0.08);
    ctx.fillStyle = COLOR.paper;
    ctx.font = `700 78px "${FONT.body}"`;
    lines.forEach((line, i) => ctx.fillText(line, 96 + (i ? 32 : 0), 420 + i * 98));
    caption(ctx, [[`${by}'S PLAYTEST NOTE`, COLOR.gold]], 96, 870, 46);
    ctx.restore();
  },
};
