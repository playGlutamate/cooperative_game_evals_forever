// Renders the trailer frame by frame in headless Chrome and pipes the frames to ffmpeg.
import { spawn } from "node:child_process";
import { once } from "node:events";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { chromium } from "playwright-core";
import { FILMS } from "./src/films.js";
import { FPS } from "./src/timeline.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".png": "image/png" };
const { values: args } = parseArgs({
  options: {
    film: { type: "string", default: "trailer" },
    scene: { type: "string" },
    still: { type: "string" },
    sheet: { type: "string" },
    out: { type: "string" },
    fps: { type: "string", default: String(FPS) },
    crf: { type: "string", default: "16" },
    preset: { type: "string", default: "slow" },
    workers: { type: "string", default: "6" },
    logo: { type: "boolean", default: false },
    raw: { type: "boolean", default: false },
    serve: { type: "boolean", default: false },
  },
});

if (!FILMS[args.film]) throw new Error(`no film called ${args.film}. Pick one of ${Object.keys(FILMS).join(", ")}`);
const { DURATION, SCENES } = FILMS[args.film];

const server = createServer((request, response) => {
  let path = normalize(join(ROOT, decodeURIComponent(new URL(request.url, "http://x").pathname)));
  if (path.endsWith(sep)) path += "index.html";
  if (!path.startsWith(ROOT + sep) || !existsSync(path)) return response.writeHead(404).end();
  response.writeHead(200, { "content-type": TYPES[extname(path)] ?? "application/octet-stream" });
  response.end(readFileSync(path));
});
server.listen(args.serve ? 8123 : 0, "127.0.0.1");
await once(server, "listening");
const url = `http://127.0.0.1:${server.address().port}/design/video/`;
if (args.serve) {
  console.log(`${url}?film=${args.film}`);
  await new Promise(() => {});
}

const slot = args.scene ? SCENES.find((s) => s.id === args.scene) : { id: args.film, start: 0, duration: DURATION };
if (!slot) throw new Error(`no scene called ${args.scene}`);
const name = args.logo ? "logo.png" : args.still ? `still_${args.still}.png` : args.sheet ? `${slot.id}_sheet.png` : `${slot.id}.mp4`;
const out = resolve(args.out ?? join(HERE, "out", name));
mkdirSync(dirname(out), { recursive: true });

const browsers = [];
/** A browser of its own per worker, because pages of one browser queue for the same GPU process. */
async function openPage() {
  const browser = await chromium.launch({
    channel: process.env.TRAILER_BROWSER ?? "chrome",
    headless: true,
    args: ["--use-angle=" + (process.platform === "darwin" ? "metal" : "swiftshader"), "--ignore-gpu-blocklist"],
  });
  browsers.push(browser);
  const page = await browser.newPage();
  page.on("pageerror", (error) => console.error("page:", error.message));
  page.on("console", (message) => message.type() === "error" && console.error("page:", message.text()));
  await page.goto(`${url}?film=${args.film}${args.raw ? "&raw" : ""}`);
  await page.evaluate(() => window.ready);
  return page;
}
const grab = async (page, time, type) =>
  Buffer.from((await page.evaluate(([t, k]) => window.frameAt(t, k), [time, type])).split(",")[1], "base64");

/**
 * Yields frames in order while several browsers draw them. Each browser takes every nth frame, and one encoder
 * gets the whole film, so there are no joins to hide.
 */
async function* frames(count, timeOf) {
  const workers = Math.max(1, Math.min(Number(args.workers), Math.ceil(count / 12)));
  const pages = await Promise.all(Array.from({ length: workers }, openPage));
  const pending = pages.map((page, i) => grab(page, timeOf(i), "image/jpeg"));
  for (const promise of pending) promise.catch(() => {});
  for (let i = 0; i < count; i++) {
    const frame = await pending[i % workers];
    const next = i + workers;
    if (next < count) {
      pending[i % workers] = grab(pages[i % workers], timeOf(next), "image/jpeg");
      pending[i % workers].catch(() => {});
    }
    yield frame;
  }
}

try {
  if (args.logo) {
    const page = await openPage();
    writeFileSync(out, Buffer.from((await page.evaluate(() => window.logoImage())).split(",")[1], "base64"));
  } else if (args.still) {
    writeFileSync(out, await grab(await openPage(), Number(args.still), "image/png"));
  } else {
    const fps = Number(args.sheet ?? args.fps);
    const count = Math.round(slot.duration * fps);
    const wav = resolve(HERE, `../music/out/${args.film}.wav`);
    const input = ["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(fps), "-i", "-"];
    const sound = existsSync(wav) ? ["-ss", String(slot.start), "-t", String(slot.duration), "-i", wav] : [];
    const encode = args.sheet
      ? ["-vf", `scale=480:-1,tile=5x${Math.ceil(count / 5)}`, "-frames:v", "1"]
      : [...sound, "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", args.preset,
        "-crf", args.crf, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        ...(sound.length ? ["-c:a", "aac", "-b:a", "320k"] : []), "-movflags", "+faststart"];
    const ffmpeg = spawn("ffmpeg", [...input, ...encode, out], { stdio: ["pipe", "inherit", "inherit"] });
    const done = once(ffmpeg, "close");
    for await (const frame of frames(count, (i) => slot.start + i / fps)) {
      if (!ffmpeg.stdin.write(frame)) await once(ffmpeg.stdin, "drain");
    }
    ffmpeg.stdin.end();
    const [code] = await done;
    if (code !== 0) throw new Error(`ffmpeg failed with ${code}`);
  }
  console.log(out);
} finally {
  await Promise.all(browsers.map((browser) => browser.close()));
  server.close();
}
