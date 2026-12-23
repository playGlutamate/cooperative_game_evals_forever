import { loadEnv } from "./lib/assets.js";
import { DURATION, FPS, HEIGHT, SCENES, WIDTH } from "./timeline.js";
import finale from "./scenes/finale.js";
import holes from "./scenes/holes.js";
import hook from "./scenes/hook.js";
import multiplayer from "./scenes/multiplayer.js";
import multiview from "./scenes/multiview.js";
import play from "./scenes/play.js";

const scenes = Object.fromEntries([hook, play, multiview, multiplayer, holes, finale].map((s) => [s.id, s]));
const canvas = document.querySelector("canvas");
canvas.width = WIDTH;
canvas.height = HEIGHT;
const ctx = canvas.getContext("2d");
let env;

function renderAt(time) {
  const now = Math.min(Math.max(time, 0), DURATION - 1e-6);
  const slot = SCENES.findLast((s) => now >= s.start - 1e-9);
  ctx.reset();
  scenes[slot.id].draw(ctx, now - slot.start, { ...env, duration: slot.duration });
}

window.ready = (async () => {
  await Promise.all(["Bungee", "Space Grotesk", "JetBrains Mono"].flatMap((f) => [`400 20px "${f}"`, `700 20px "${f}"`]).map((f) => document.fonts.load(f)));
  env = await loadEnv();
  for (const scene of Object.values(scenes)) await scene.load(env);
  renderAt(0);
})();

/** Used by render.mjs. Returns one frame as an image data URL. */
window.frameAt = (time, type = "image/png") => {
  renderAt(time);
  return canvas.toDataURL(type, 0.97);
};

const scrub = document.querySelector("input");
scrub.max = DURATION;
scrub.step = 1 / FPS;
scrub.oninput = () => renderAt(Number(scrub.value));
