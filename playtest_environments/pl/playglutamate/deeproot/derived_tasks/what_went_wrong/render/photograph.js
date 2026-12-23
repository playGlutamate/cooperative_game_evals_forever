// node photograph.js page.html frames.json folder: one PNG for each frame of the film, at twice the final size.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

// Runs in the page. The camera stands where it sees the keeper, and whatever creature is close, best.
function look(frame) {
  const player = window.deeproot, { film, world } = player;
  player.seek(player.timeline.second(frame) + (frame === film.count - 1 ? 0.12 : 0.02), 0.4);
  const keeper = film.playerAt(frame).pos, chest = add3(keeper, [0, 1.2, 0]);
  const near = (film.frames[frame].mobs ?? []).filter((m) => len3(sub3(m.pos, keeper)) < 6).map((m) => add3(m.pos, [0, 0.6, 0]));
  let best = -1;
  for (const far of [8, 6]) for (const tilt of [0.45, 0.7, 1]) for (let i = 0; i < 24; i++) {
    const turn = (i * Math.PI) / 12, eye = add3(chest, [Math.sin(turn) * Math.cos(tilt), Math.sin(tilt), Math.cos(turn) * Math.cos(tilt)], far);
    const sees = (p) => Math.min(1, (world.reach(p, eye) + 0.7) / len3(sub3(eye, p)));
    const score = sees(chest) * 6 + sees(add3(chest, [0, -0.8, 0])) * 2 + near.reduce((sum, p) => sum + sees(p), 0) / Math.max(1, near.length) * 3 - tilt * 0.8 + far * 0.1;
    if (score > best) { best = score; player.manual = { turn, tilt, far }; }
  }
  // Once the tree grows, the picture is about the tree.
  if (frame >= film.bloomFrame) {
    const target = add3(film.heart, [0, 6, 0]), eyes = Array.from({ length: 24 }, (_, i) => add3(target, [Math.sin((i * Math.PI) / 12) * 25, 7, Math.cos((i * Math.PI) / 12) * 25]));
    const eye = eyes.sort((a, b) => world.reach(b, target) - world.reach(a, target))[0];
    player.manualView = () => ({ eye, target, fov: 0.85, shot: "tree", free: true });
    player.draw(1);
    return;
  }
  // No room for a camera: cut the ground open beside the keeper, as the film player does, and look in from there.
  delete player.manualView;
  player.rig.shot = null;
  player.draw(1);
  if (len3(sub3(player.renderer.lens.eye, chest)) < 4.5) {
    const size = film.size, cuts = [0, 2].flatMap((axis) => [1, -1].map((side) => ({ axis, side, at: Math.floor(keeper[axis]) })));
    const depth = ({ axis, side, at }) => (side > 0 ? size[axis] - at : at), slice = cuts.sort((a, b) => depth(a) - depth(b))[0];
    const turn = slice.axis === 0 ? (slice.side * Math.PI) / 2 : slice.side > 0 ? 0 : Math.PI;
    const eye = add3(chest, [Math.sin(turn + 0.25) * 8, 1.6, Math.cos(turn + 0.25) * 8]);
    player.manualView = () => ({ eye, target: chest, fov: 0.85, shot: "cut", free: true, slice });
  }
  player.rig.shot = null;
  player.draw(1);
}

(async () => {
  const [page, plan, folder] = process.argv.slice(2);
  const { width, height, frames } = JSON.parse(fs.readFileSync(plan, "utf8"));
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const tab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
  await tab.goto(`file://${path.resolve(page)}?still&sharp&motion&every`);
  await tab.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 30000 });
  // Hearts, food, the bag and the dial of the day stay. Everything that tells the step goes.
  await tab.addStyleTag({ content: "header, section, #card, #track, #controls { display: none !important } * { transition: none !important } #bag li { display: block !important }" });
  for (const [name, frame] of Object.entries(frames)) {
    await tab.evaluate(look, frame);
    await tab.screenshot({ path: path.join(folder, `${name}.png`) });
  }
  await browser.close();
})();
