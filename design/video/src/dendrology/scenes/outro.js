// What a designer gets back, in the models' own words, and then the end card.
import { inOut, ramp, out } from "../../lib/ease.js";
import { drawLogo } from "../../lib/logo.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { backdrop, fade, measure, quote, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { check, pace, run, screen, transcript } from "../game.js";

const CALL = 6 * BEAT;
const REPO = "github.com/playGlutamate/cooperative_game_evals_forever";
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
    backdrop(ctx, t);
    fade(ctx, 1 - ramp(t, CALL - 0.2, CALL), (layer) => this.notes(layer, t));
    if (t >= CALL - 1e-6) this.call(ctx, t - CALL, t, env);
  },

  notes(ctx, t) {
    say(ctx, t + 0.1, ["Playtest notes *for the designer*"], { y: 150, size: 84, stagger: 0.05 });
    for (const { start, x, one, reel, label, text } of NOTES) {
      fade(ctx, ramp(t, start, start + 0.25), (layer) => {
        layer.translate(0, 40 * (1 - out(ramp(t, start, start + 0.5))));
        screen(layer, one.picture(reel, t), x, 226, 720);
      });
      quote(ctx, t - start - 0.15, { x: x - 12, y: 746, width: 744, label, text, size: 42 });
    }
  },

  /** The end card, `k` seconds after it starts. Everything has landed by 0.8 s, and only the runners move after that. */
  call(ctx, k, t, env) {
    drawLogo(ctx, { x: 960, y: 318, scale: 0.5, progress: ramp(k, -0.15, 0.5), sprites: env.sprites, spin: 0.02 + t * 0.05 });
    say(ctx, k - 0.1, ["Author an eval today"], { y: 736, size: 132, stagger: 0.05 });
    say(ctx, k - 0.2, ["Make a level. See if agents can beat it."], { y: 822, size: 54, weight: 500, color: COLOR.quiet, stagger: 0.03 });
    const show = ramp(k, 0.35, 0.6);
    const width = measure(ctx, REPO, 48) + 110;
    ctx.save();
    ctx.globalAlpha *= show;
    ctx.translate(960, 934 + 18 * (1 - inOut(show)));
    ctx.fillStyle = COLOR.hot;
    ctx.beginPath();
    ctx.roundRect(-width / 2, -48, width, 96, 48);
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.font = `600 48px "${FONT.display}"`;
    ctx.textAlign = "center";
    ctx.fillText(REPO, 0, 16);
    ctx.restore();
  },
};
