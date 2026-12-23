import { image } from "../../lib/assets.js";
import { chapter, stamp } from "../../lib/chapter.js";
import { arrive, backdrop, caption, player } from "../../lib/cursor.js";
import { lerp, outBack, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { BEAT } from "../../timeline.js";
import { TASKS, pace, screen, transcript } from "../game.js";

const at = (beat) => beat * BEAT;
const RENAME = at(3);
const PLAY = at(5);
const SMAK = at(7);
const PASSED = at(8);
const RUN = "patch_turbosmak/rollouts/claude-opus-5-6";
const ID = "20261223T074158Z-patch_turbosmak-claude-opus-5-6";
// Whole lines of Opus 5.6's patch, from its transcript: the name, and four times the foe's Vigor as the blow.
const PATCH = ["d[NAME:NAME+10]=b'TURBOSMAK\\0'", "ldrh r0, [r0, #2]", "lsls r0, r0, #2"];

export default {
  id: "change",
  hits: [[RENAME, 0.3], [SMAK, 0.7], [PASSED, 0.3]],

  async load() {
    const calls = await transcript(RUN, ID);
    const command = calls.map((call) => call.arguments?.command ?? "").find((text) => text.includes("cat > build.py")) ?? "";
    const wrote = command.split("\n").map((line) => line.replace(/^(1:)?\s+/, "").split("; struct")[0]);
    for (const line of PATCH) if (!wrote.includes(line)) throw new Error(`not in the recorded patch: ${line}`);
    // The patched ROM is not in the repository. These are the pictures that the grader kept of a battle on it:
    // the menu, the turn in which the move is used, and the end.
    const names = ["0006", ...Array.from({ length: 31 }, (_, i) => `0007_${String(i).padStart(2, "0")}`)];
    this.film = await Promise.all(names.map((name) => image(`${TASKS}/${RUN}/${ID}/frames/${name}.png`)));
    this.reel = pace([[PLAY + 0.42, 0], [PLAY + 0.43, 1], [PLAY + 0.6, 11], [SMAK, 15], [SMAK + 0.2, 18.5], [PASSED, 24], [PASSED + 0.3, 31]]);
  },

  draw(ctx, t) {
    backdrop(ctx, 800, 560);
    if (t < PLAY - 1e-6) this.patch(ctx, t);
    else this.play(ctx, t);
    ctx.save();
    arrive(ctx, t, 0.7);
    player(ctx, "CLAUDE OPUS 5.6");
    ctx.restore();
    chapter(ctx, t, 7, "CHANGE THE GAME");
  },

  patch(ctx, t) {
    ctx.save();
    arrive(ctx, t, 0.72);
    const renamed = t >= RENAME - 1e-6;
    caption(ctx, [["NO SOURCE CODE. ", COLOR.paper], ["IT PATCHED THE ROM.", COLOR.gold]], 96, 980, 82);
    const pop = renamed ? lerp(1.35, 1, outBack(ramp(t, RENAME, RENAME + 0.16))) : 1;
    ctx.save();
    ctx.translate(960, 420);
    ctx.scale(pop, pop);
    caption(ctx, [[renamed ? "TURBOSMAK" : "SCRAPE", renamed ? COLOR.hot : COLOR.paper]], 0, 60, renamed ? 230 : 180, { align: "center" });
    ctx.restore();
    ctx.restore();
    if (!renamed) return;
    ctx.fillStyle = "#151821";
    ctx.beginPath();
    ctx.roundRect(396, 560, 1128, 270, 18);
    ctx.fill();
    ctx.font = `700 48px "${FONT.mono}"`;
    let left = Math.floor(PATCH.join("").length * ramp(t, RENAME + 0.1, PLAY - 0.25));
    PATCH.forEach((line, row) => {
      ctx.fillStyle = COLOR.win;
      ctx.fillText(line.slice(0, Math.max(0, left)), 446, 636 + row * 72);
      left -= line.length;
    });
  },

  play(ctx, t) {
    const done = t >= PASSED - 1e-6;
    screen(ctx, this.film[Math.min(this.film.length - 1, Math.floor(this.reel(t)))], 96, 186, 1200, { edge: done ? COLOR.win : undefined });
    if (t < SMAK - 1e-6) return;
    const pop = lerp(1.6, 1, outBack(ramp(t, SMAK, SMAK + 0.16)));
    ctx.save();
    ctx.translate(1590, 420);
    ctx.scale(pop, pop);
    caption(ctx, [["ONE", COLOR.paper]], 0, 0, 150, { align: "center" });
    caption(ctx, [["HIT.", COLOR.hot]], 0, 150, 150, { align: "center" });
    ctx.restore();
    stamp(ctx, t - PASSED, { x: 1590, y: 800, passed: true, note: "10 OF 10 CHECKS", scale: 0.76 });
  },
};
