import { loadEnv } from "./lib/assets.js";
import { LOGO, drawLogo } from "./lib/logo.js";
import { createPost } from "./lib/post.js";
import { FILMS } from "./films.js";
import { FPS, HEIGHT, WIDTH } from "./timeline.js";
import finale from "./scenes/finale.js";
import holes from "./scenes/holes.js";
import hook from "./scenes/hook.js";
import multiplayer from "./scenes/multiplayer.js";
import multiview from "./scenes/multiview.js";
import play from "./scenes/play.js";
import dendrology from "./dendrology/scenes.js";
import { FINISH } from "./dendrology/look.js";
import fun from "./fun/scenes.js";

const film = new URLSearchParams(location.search).get("film") ?? "trailer";
const { DURATION, SCENES } = FILMS[film];
const cast = { trailer: [hook, play, multiview, multiplayer, holes, finale], dendrology, fun };
const scenes = Object.fromEntries(cast[film].map((s) => [s.id, s]));
const screen = document.querySelector("canvas");
const stage = document.createElement("canvas");
screen.width = stage.width = WIDTH;
screen.height = stage.height = HEIGHT;
const ctx = stage.getContext("2d");
// A scene may export `hits`, a list of `[seconds, power]` that shake and glow, counted from the start
// of the scene. Use it for events in the story only.
const finish = createPost(screen, {
  scenes: SCENES,
  look: { dendrology: FINISH, fun: FINISH }[film],
  hits: SCENES.flatMap(({ id, start }) => (scenes[id].hits ?? []).map(([at, power]) => ({ time: start + at, power }))),
});
const raw = new URLSearchParams(location.search).has("raw");
let env;

/** A scene with moving pictures too big to keep in memory has `need(t)`, which fetches those of one frame. */
async function renderAt(time) {
  const now = Math.min(Math.max(time, 0), DURATION - 1e-6);
  const slot = SCENES.findLast((s) => now >= s.start - 1e-9);
  await scenes[slot.id].need?.(Math.max(0, now - slot.start));
  ctx.reset();
  scenes[slot.id].draw(ctx, Math.max(0, now - slot.start), { ...env, duration: slot.duration });
  if (!raw) finish(stage, now);
}

window.ready = (async () => {
  const fonts = ["Bungee", "Space Grotesk", "JetBrains Mono"].flatMap((f) => [`400 20px "${f}"`, `700 20px "${f}"`]);
  await Promise.all(['600 20px "Wix Madefor Display"', ...fonts].map((f) => document.fonts.load(f)));
  env = await loadEnv();
  for (const scene of Object.values(scenes)) await scene.load(env);
  await renderAt(0);
})();

/** Used by render.mjs. Returns one frame as an image data URL. */
window.frameAt = async (time, type = "image/png") => {
  await renderAt(time);
  return (raw ? stage : screen).toDataURL(type, 0.97);
};

/** Used by `render.mjs --logo`. The finished logo on a transparent background, as a PNG data URL. */
window.logoImage = (scale = 2) => {
  const sheet = document.createElement("canvas");
  sheet.width = LOGO.width * scale;
  sheet.height = LOGO.height * scale;
  drawLogo(sheet.getContext("2d"), { x: sheet.width / 2, y: sheet.height / 2, scale, sprites: env.sprites });
  return sheet.toDataURL("image/png");
};

const scrub = document.querySelector("input");
scrub.max = DURATION;
scrub.step = 1 / FPS;
scrub.oninput = () => renderAt(Number(scrub.value));
