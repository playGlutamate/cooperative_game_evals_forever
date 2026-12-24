// Draws the pictures of Deeproot that the "Is it fun?" trailer plays, with the game's own film player, into out/fun/shots/.
//   node src/fun/record.mjs                  every shot that is missing
//   node src/fun/record.mjs hook_worm aloud_1  these, again
//   --sheet                                  six small pictures of each shot, to look at before the long wait
// It needs what gather.py has put into out/fun/. A shot in shots.js says which film, which frames and where the camera is.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";
import { chromium } from "playwright-core";
import { RATE, SHOTS } from "./shots.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../../../..");
const OUT = resolve(HERE, "../../out/fun");
const DIR = "playtest_environments/pl/playglutamate/deeproot/environment";
const GAME = join(ROOT, DIR);
const { values: args, positionals } = parseArgs({
  allowPositionals: true,
  options: { sheet: { type: "boolean", default: false }, workers: { type: "string", default: "2" } },
});

/** Runs in the page: sets the player up for one shot. Afterwards `window.shoot(i)` draws its picture number `i`. */
function prepare({ shot, rate, size }) {
  const player = window.deeproot;
  const { film, world, director } = player;
  // The film player's own cameras, for a fight: they know how to keep the keeper and the worm in one picture.
  window.own ??= { camera: director.camera.bind(director), timeline: player.timeline };
  const LEAD = 1.5; // Lived through before the first picture, so that the air is not empty.
  const last = film.count - 1;
  const marks = shot.frames.map(([second, frame]) => [second + LEAD, Math.min(last, frame)]);
  const frame = (s) => {
    const next = marks.findIndex(([time]) => time > s);
    if (next < 0) return marks.at(-1)[1];
    const [a, b] = next === 0 ? [marks[0], marks[1]] : [marks[next - 1], marks[next]];
    return clamp(a[1] + ((s - a[0]) / (b[0] - a[0])) * (b[1] - a[1]), 0, last);
  };
  const second = (f) => {
    for (let s = 0; s < shot.seconds + LEAD; s += 1 / 30) if (frame(s) >= f) return s;
    return f > frame(shot.seconds + LEAD) ? Infinity : 0;
  };
  player.timeline = { frame, second, length: shot.seconds + LEAD + 1, rate: () => 7 };
  player.hud = () => {};
  player.manual = null;
  player.rig.shot = null;
  player.fit = null;
  const box = player.renderer.canvas;
  box.getBoundingClientRect = () => ({ left: 0, top: 0, width: size[0], height: size[1] });
  player.renderer.setQuality({ scale: 1, shadow: 2048, shadowEvery: 2 });

  const cam = shot.camera;
  const along = (path, f) => { const i = Math.floor(f); return mix3(path[i], path[Math.min(i + 1, last)], f - i); };
  const [X, , Z] = film.size;
  const token = { kind: cam.kind ?? "orbit" };
  const aim = (turn, u) => {
    const e = cam.even ? u : smooth(0, 1, u);
    const f = frame(LEAD + u * shot.seconds);
    const pair = (v, k) => (Array.isArray(v) ? mix(v[0], v[1], k) : v);
    const middle = cam.at ?? (cam.kind === "wide" ? [X / 2, film.heart[1] - 7, Z / 2] : cam.kind === "bloom" ? film.heart : along(cam.close ? director.path : director.slow, f));
    const angle = turn + (u - 0.5) * (cam.sweep ?? 0.3);
    const target = add3(middle, [0, pair(cam.up ?? 1.1, e), 0]);
    const eye = [middle[0] + Math.sin(angle) * pair(cam.far, e), middle[1] + pair(cam.high, e), middle[2] + Math.cos(angle) * pair(cam.far, e)];
    // `side` moves the subject away from the middle of the picture, to leave room for words.
    const across = unit3(cross3(sub3(target, eye), [0, 1, 0]));
    const push = cam.side ?? 0;
    return { eye: add3(eye, across, push), target: add3(target, across, push), fov: pair(cam.fov ?? 0.8, e), shot: token, free: ["wide", "bloom", "section"].includes(token.kind) };
  };
  let turn = cam.turn;
  if (cam.own) turn = 0;
  if (turn === undefined) {
    // The side from which the keeper is seen best, and rather from the front.
    let best = -Infinity;
    for (let i = 0; i < 24; i++) {
      const angle = (i * Math.PI) / 12;
      let score = 0;
      for (const u of [0.05, 0.35, 0.65, 0.95]) {
        const f = frame(LEAD + u * shot.seconds), { eye } = aim(angle, u);
        player.applyFrame(Math.floor(f), true);
        const chest = add3(film.playerAt(f).pos, [0, 1.1, 0]);
        score += Math.min(1, world.reach(chest, eye) / len3(sub3(eye, chest)));
        score += Math.cos(angle - (film.playerAt(f).yaw * Math.PI) / 180 - 0.5) * 0.12;
      }
      if (score > best) [best, turn] = [score, angle];
    }
  }
  const slice = cam.slice && ((f) => ({ ...cam.slice, at: Math.floor(film.playerAt(f).pos[cam.slice.axis]) }));
  director.camera = cam.own ? (s) => window.own.camera(window.own.timeline.second(frame(s)) + (frame(s) % 1) * 0.1) : (s) => ({ ...aim(turn, clamp((s - LEAD) / shot.seconds)), slice: slice ? slice(frame(s)) : null });
  player.seek(LEAD);
  let done = 0;
  window.shoot = (i, quality) => {
    while (done < i) { player.second += 1 / rate; player.advance(1 / rate); done++; }
    player.draw(1 / rate);
    return box.toDataURL("image/jpeg", quality);
  };
  return turn;
}

/** The film player as it was at a commit, so that a session is seen with the art that its player saw. */
function player(commit) {
  if (!commit) return join(GAME, "web/film_page.py");
  const place = join(OUT, `web-${commit}`);
  if (!existsSync(place)) {
    mkdirSync(place, { recursive: true });
    const packed = execFileSync("git", ["archive", commit, `${DIR}/web`], { cwd: ROOT, maxBuffer: 1 << 28 });
    execFileSync("tar", ["-x", "-C", place], { input: packed });
  }
  return join(place, DIR, "web/film_page.py");
}

const grab = async (page, i, quality) => Buffer.from((await page.evaluate(([n, q]) => window.shoot(n, q), [i, quality])).split(",")[1], "base64");

async function record(browser, shot) {
  const source = shot.film.startsWith("films/") ? join(GAME, shot.film) : join(OUT, shot.film);
  if (!existsSync(source)) return console.log(`${shot.id}: no film ${shot.film} yet`);
  const page = await browser.newPage({ viewport: { width: 320, height: 180 } });
  try {
    page.on("pageerror", (error) => console.error(`${shot.id}:`, error.message));
    const html = join(OUT, `${shot.id}.${args.sheet ? "look" : "part"}.html`);
    mkdirSync(OUT, { recursive: true });
    execFileSync("python3", [player(shot.web), source, html, "--note", "trailer"]);
    await page.goto(`${pathToFileURL(html)}?still&bare&motion`);
    await page.waitForSelector("html[data-ready]");
    const size = args.sheet ? [640, 360] : (shot.size ?? [1600, 900]);
    const pace = shot.rate ?? (Number(process.env.ROUGH) || RATE); // ROUGH=10 for a first cut.
    const rate = args.sheet ? 5 / shot.seconds : pace;
    const turn = await page.evaluate(prepare, { shot, rate: args.sheet ? 30 : pace, size });
    const count = args.sheet ? 6 : Math.ceil(shot.seconds * pace) + 1;
    const [folder, part] = [join(OUT, args.sheet ? "looks" : "shots", shot.id), join(OUT, `${shot.id}.${args.sheet ? "look" : "part"}`)];
    rmSync(part, { recursive: true, force: true });
    mkdirSync(part, { recursive: true });
    for (let i = args.sheet ? 0 : Math.floor((shot.from ?? 0) * pace); i < count; i++) {
      const picture = await grab(page, args.sheet ? Math.round((i / rate) * 30) : i, 0.93);
      writeFileSync(join(part, `${String(i).padStart(4, "0")}.jpg`), picture);
    }
    writeFileSync(join(part, "shot.json"), JSON.stringify({ ...shot, count, rate: pace }));
    rmSync(folder, { recursive: true, force: true });
    mkdirSync(dirname(folder), { recursive: true });
    renameSync(part, folder);
    rmSync(html);
    console.log(`${shot.id}: ${count} pictures, seen from ${turn.toFixed(2)}`);
  } finally {
    await page.close();
  }
}

/** A shot is drawn again only if its entry in shots.js has changed. */
function fresh(shot) {
  const file = join(OUT, args.sheet ? "looks" : "shots", shot.id, "shot.json");
  if (!existsSync(file)) return false;
  const { count, ...known } = JSON.parse(readFileSync(file, "utf8"));
  const { rate = RATE, ...wish } = shot;
  return JSON.stringify(known) === JSON.stringify({ ...wish, rate });
}

const wanted = SHOTS.filter((shot) => (positionals.length ? positionals.includes(shot.id) : !fresh(shot)));
const queue = [...wanted];
await Promise.all(Array.from({ length: Number(args.workers) }, async () => {
  const browser = await chromium.launch({
    channel: process.env.TRAILER_BROWSER ?? "chrome",
    headless: true,
    args: ["--use-angle=" + (process.platform === "darwin" ? "metal" : "swiftshader"), "--ignore-gpu-blocklist"],
  });
  try {
    for (let shot = queue.shift(); shot; shot = queue.shift()) await record(browser, shot);
  } finally {
    await browser.close();
  }
}));
