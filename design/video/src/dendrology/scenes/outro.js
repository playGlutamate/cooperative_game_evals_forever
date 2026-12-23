// What a designer gets back, in the models' own words, and then the end card.
import { out, ramp } from "../../lib/ease.js";
import finale from "../../scenes/finale.js";
import { BEAT } from "../../timeline.js";
import { check, pace, run, screen, transcript } from "../game.js";
import { backdrop, fade, quote, say } from "../look.js";

const CALL = 6 * BEAT;
// Hard spaces keep a line from ending on one lone word. Each note, and the moment of that model's battle that it is about.
const NOTES = [
  { start: 0.1, x: 200, run: "images_opus", model: "claude-opus-5-6", label: "Fun, says Opus 5.6", text: "\u201c...blocking the big hit...\u00a0felt\u00a0great\u201d" },
  { start: 2 * BEAT, x: 1000, run: "images_haiku", model: "claude-haiku-5-5", label: "Confusing, says Haiku 5.5", text: "\u201cMoves that were unaffordable looked selectable.\u201d" },
];

export default {
  id: "outro",

  async load() {
    await Promise.all(NOTES.map(async (note) => {
      note.one = await run(note.run);
      const { at } = note.one;
      // Opus 5.6 takes ROOT under Gold Leaves, and it holds. Haiku 5.5 presses A on a Pinecone that it cannot pay for.
      note.reel = note.run === "images_opus"
        ? pace([[0, at(17, 112)], [0.7, at(17, 190)], [1.3, at(17, 300)], [CALL, at(17, 340)]])
        : pace([[0, at(1, 0)], [note.start + 0.3, at(1, 0)], [note.start + 0.5, at(1, 12)], [CALL, at(3, -1)]]);
      await note.one.need(CALL + 0.3, note.reel);
      const said = await transcript(`play_from_images/rollouts/${note.model}`, `20261223T071136Z-play_from_images-${note.model}`);
      check(note.text.replace(/[\u201c\u201d]/g, "").replaceAll("\u00a0", " "), said.at(-1).text);
    }));
  },

  draw(ctx, t, env) {
    backdrop(ctx);
    fade(ctx, 1 - ramp(t, CALL - 0.2, CALL), (layer) => this.notes(layer, t));
    if (t < CALL - 1e-6) return;
    // The end card of the Carrot Count Sheep trailer, so that both films ask for the same thing in the same words.
    fade(ctx, ramp(t, CALL, CALL + 0.2), (layer) => {
      finale.field(layer);
      finale.call(layer, env, 0.02 + t * 0.09);
    });
  },

  notes(ctx, t) {
    say(ctx, t + 0.1, ["Playtest notes *for the designer*"], { y: 160, size: 84, stagger: 0.05 });
    for (const { start, x, one, reel, label, text } of NOTES) {
      fade(ctx, ramp(t, start, start + 0.25), (layer) => {
        layer.translate(0, 40 * (1 - out(ramp(t, start, start + 0.5))));
        screen(layer, one.picture(reel, t), x, 226, 720);
      });
      quote(ctx, t - start - 0.15, { x: x - 12, y: 746, width: 744, label, text, size: 42 });
    }
  },
};
