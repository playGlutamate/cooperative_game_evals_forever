import { image } from "../../lib/assets.js";
import { chapter, stamp } from "../../lib/chapter.js";
import { out, ramp } from "../../lib/ease.js";
import { COLOR, FONT } from "../../lib/theme.js";
import { backdrop, card, fade, say } from "../../lib/type.js";
import { BEAT } from "../../timeline.js";
import { TASKS, pace, run, screen, transcript } from "../game.js";

const at = (beat) => beat * BEAT;
const IN = 0.95;
const PATCHED = at(4.25);
const PLAY = at(6.5);
const SMAK = at(8);
const PASSED = at(9.75);
const VIEW = { x: 852, y: 256, width: 960 };
const TASK = "patch_turbosmak/rollouts/claude-opus-5-6";
const ID = "20261223T074158Z-patch_turbosmak-claude-opus-5-6";
// Whole lines of Opus 5.6's patch, from its transcript: the new name, and the damage worked out from the foe's Vigor.
const PATCH = ["d[NAME:NAME+10]=b'TURBOSMAK\\0'", "ldrh r0, [r0, #2]", "lsls r0, r0, #2"];
// What the grader checked, in plain words, with the names of its checks.
const CHECKS = [
  ["The new name shows", ["name_in_menu", "name_in_message"]],
  ["The new move works", ["ko_first_turn", "ko_later", "ko_rooted", "ko_weakened"]],
  ["The other moves still work", ["other_moves_unchanged"]],
  ["The foe plays as before", ["ginkgo_unchanged", "pine_falls_first"]],
  ["The sound is unchanged", ["sound_unchanged"]],
];
const TICKS = CHECKS.map((_, i) => PLAY + 0.25 + i * 0.27);

export default {
  id: "change",

  async load() {
    const calls = await transcript(TASK, ID);
    const command = calls.map((call) => call.arguments?.command ?? "").find((text) => text.includes("cat > build.py")) ?? "";
    const wrote = command.split("\n").map((line) => line.replace(/^(1:)?\s+/, "").split("; struct")[0]);
    for (const line of PATCH) if (!wrote.includes(line)) throw new Error(`not in the recorded patch: ${line}`);
    const shown = CHECKS.flatMap(([, names]) => names);
    for (const rollout of [`${TASK}/${ID}`, `${TASK}/${ID}`.replaceAll("opus-5-6", "haiku-5-5")]) {
      const { verdict } = await (await fetch(`${TASKS}/${rollout}/rollout.json`)).json();
      const passed = verdict.checks.filter((one) => one.passed).map((one) => one.name);
      if (verdict.checks.length !== 10 || shown.length !== 10 || !shown.every((name) => passed.includes(name))) throw new Error(`the grader's checks differ: ${rollout}`);
    }

    // The menu of the original game. Then the patched one: its ROM is not in the repository, so these are the pictures
    // that the grader kept of a battle on it.
    const original = await run("images_haiku");
    const menu = () => original.at(1, -1);
    await original.need(0.1, menu);
    this.before = original.picture(menu, 0);
    const names = ["0001", "0006", ...Array.from({ length: 31 }, (_, i) => `0007_${String(i).padStart(2, "0")}`)];
    this.film = await Promise.all(names.map((name) => image(`${TASKS}/${TASK}/${ID}/frames/${name}.png`)));
    this.reel = pace([
      [PLAY - 0.001, 0], [PLAY, 1], [PLAY + 0.3, 1], [PLAY + 0.301, 12], [SMAK, 16], [SMAK + 0.35, 20], [PASSED - 0.2, 26], [PASSED + 0.3, 32],
    ]);
  },

  draw(ctx, t) {
    backdrop(ctx, t);
    const picture = t < PATCHED ? this.before : this.film[Math.min(this.film.length - 1, Math.floor(this.reel(t) + 1e-6))];
    fade(ctx, ramp(t, IN, IN + 0.25), (all) => {
      const label = t < PATCHED ? "The original game" : "The patched game";
      say(all, 9, [label], { x: VIEW.x - 8, y: 226, size: 32, align: "left", color: t < PATCHED ? COLOR.quiet : COLOR.hot });
      screen(all, picture, VIEW.x, VIEW.y, VIEW.width);
      this.name(all, t);
    });
    fade(ctx, 1 - ramp(t, PLAY - 0.2, PLAY), (all) => this.patch(all, t));
    this.checks(ctx, t);
    stamp(ctx, t - PASSED, { x: VIEW.x + VIEW.width / 2, y: 978, passed: true, note: "Both models passed 10 of 10 checks" });
    say(ctx, t - IN, ["Shown: Opus 5.6"], { x: 1824, y: 88, size: 34, align: "right", color: COLOR.quiet });
    chapter(ctx, t, 7, "Patch the ROM directly with a new move");
  },

  /** Rings the move's name in the game's own menu, before and after. */
  name(ctx, t) {
    const show = ramp(t, IN + 0.3, IN + 0.55) * (1 - ramp(t, PLAY, PLAY + 0.2));
    if (show <= 0) return;
    const pixel = VIEW.width / 240;
    ctx.save();
    ctx.globalAlpha *= show;
    ctx.strokeStyle = COLOR.hot;
    ctx.lineWidth = 9;
    ctx.beginPath();
    ctx.roundRect(VIEW.x - 2, VIEW.y + 119 * pixel, 122 * pixel, 19 * pixel, 18);
    ctx.stroke();
    ctx.restore();
  },

  patch(ctx, t) {
    say(ctx, t - IN - 0.1, ["No source code,", "so it edits", "the ROM itself"], { x: 96, y: 310, size: 72, align: "left", stagger: 0.05 });
    if (t < PATCHED) return;
    fade(ctx, ramp(t, PATCHED, PATCHED + 0.2), (all) => {
      card(all, 96, 560, 700, 270, () => {
        all.fillStyle = COLOR.quiet;
        all.font = `600 28px "${FONT.body}"`;
        all.fillText("From Opus 5.6's patch", 132, 612);
        all.font = `700 33px "${FONT.mono}"`;
        all.fillStyle = COLOR.ink;
        let left = Math.floor(PATCH.join("").length * ramp(t, PATCHED + 0.05, PATCHED + 0.6));
        PATCH.forEach((line, row) => {
          all.fillText(line.slice(0, Math.max(0, left)), 132, 676 + row * 54);
          left -= line.length;
        });
      });
    });
  },

  /** The grader's checks tick off while the patched game plays on. */
  checks(ctx, t) {
    say(ctx, t - PLAY, ["And the game *still works*"], { x: 96, y: 300, size: 56, align: "left", stagger: 0.05 });
    CHECKS.forEach(([text], i) => {
      const k = ramp(t, TICKS[i], TICKS[i] + 0.2);
      if (k <= 0) return;
      const y = 412 + i * 92;
      ctx.save();
      ctx.globalAlpha *= k;
      ctx.translate(0, 14 * (1 - out(k)));
      ctx.fillStyle = COLOR.win;
      ctx.beginPath();
      ctx.arc(122, y - 14, 26, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#fff";
      ctx.lineWidth = 6;
      ctx.lineCap = ctx.lineJoin = "round";
      ctx.beginPath();
      for (const [dx, dy] of [[-11, 0], [-3, 9], [12, -9]]) ctx.lineTo(122 + dx, y - 14 + dy);
      ctx.stroke();
      say(ctx, 9, [text], { x: 172, y, size: 44, align: "left", weight: 500 });
      ctx.restore();
    });
  },
};
