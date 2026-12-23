// Plays the game in a canvas. The server flies every comet; this page aims, shows the flight and makes the sound.
import * as clip from "./clip.js";
import { chime, crash, isOn, launch as whoosh, toggle } from "./sound.js";

const STEPS_PER_SECOND = 120;
const SPEEDS = [[80, [92, 84, 255]], [220, [64, 178, 255]], [360, [120, 255, 226]], [500, [255, 226, 130]], [700, [255, 132, 92]]];
const ENDS = {
  crashed: "Crashed. Drag from the comet to try again.",
  lost: "Lost in deep space. Try again.",
  faded: "The comet burned out. Try again.",
  cleared: "Every ring threaded!",
};
// Said after a few misses on one level. Most people throw too hard at first.
const STUCK = 4;
const HINTS = {
  1: "Hint: throw gently, with a power under 10, and let the comet fall back. Away from the planet works too.",
  2: "Hint: a power between 10 and 25 is slow enough to swing round both planets.",
  3: "Hint: this one needs speed. Try a power between 50 and 70.",
};
const $ = (id) => document.getElementById(id);
const canvas = $("game");
const pen = canvas.getContext("2d");
const upright = matchMedia("(max-aspect-ratio: 1/1)");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

let view, sky, planets = {};
let aim = { angle: 0, power: 50 };
let flight = null; // { path, rings, end, step }
let old = []; // Paths of earlier launches on this level.
let threaded = new Map(); // Ring number to the time it was threaded, for its flash.
let sparks = [];
let taken = null; // The last flight as a video, with its name.
let shake = 0, dragging = false, busy = false, fast = false;

// An upright screen shows the scene turned a quarter, with the game's right at the top.
function turnScene() {
  [canvas.width, canvas.height] = upright.matches ? [900, 1600] : [1600, 900];
}
upright.addEventListener("change", turnScene);
turnScene();

const picture = (url) => new Promise((resolve, reject) => {
  const image = new Image();
  image.onload = () => resolve(image);
  image.onerror = () => reject(new Error(`could not load ${url}`));
  image.src = url;
});

const say = (error) => { $("message").textContent = error.message; };

async function ask(path, body) {
  const response = await fetch(path, body === undefined ? {} : { method: "POST", body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function open(next) {
  clip.drop();
  taken = null;
  view = next;
  // The level can be played at once. Its pictures appear as they arrive.
  if (sky?.level !== next.state.level) {
    sky = { level: next.state.level, image: null };
    const wanted = sky;
    picture(`/sky/${next.state.level}.png`).then((image) => { wanted.image = image; }).catch(say);
  }
  for (const { look } of next.level.bodies) {
    if (look in planets) continue;
    planets[look] = null;
    picture(`/planet/${look}.png`).then((image) => { planets[look] = image; }).catch(say);
  }
  aim = { angle: next.state.angle, power: next.state.power };
  flight = null;
  old = [];
  threaded = new Map();
  $("message").textContent = "Drag from the comet to aim. Let go to launch.";
  words();
}

function words() {
  const { state, level } = view;
  const count = state.launches.filter((l) => l.level === state.level).length;
  const signed = aim.angle > 180 ? aim.angle - 360 : aim.angle;
  $("title").textContent = level.title;
  $("progress").textContent = `Level ${state.level} of ${level.count}, launch ${count}`;
  $("rings").textContent = `${threaded.size} / ${level.rings.length} rings`;
  $("aim").textContent = `${signed.toFixed(1)}° at power ${aim.power.toFixed(1)}`;
  $("clip").hidden = taken === null || flying();
  $("next").hidden = !(state.cleared && !flying() && state.level < level.count);
}

const flying = () => flight !== null && flight.step < flight.path.length - 1;

async function launch() {
  if (busy || flying() || view.state.cleared) return;
  busy = true;
  try {
    const result = await ask("/api/step", { name: "launch", args: aim });
    if (flight) old = [...old.slice(-3), flight.path];
    view = { state: result.state, level: result.level };
    flight = { ...result.flight, step: 0 };
    threaded = new Map();
    $("message").textContent = "";
    taken = null;
    const name = `perihelion-${view.level.title.toLowerCase().replaceAll(" ", "-")}-${aim.angle}-${aim.power}`;
    clip.start((video) => { taken = { video, name }; words(); });
    whoosh(aim.power);
    words();
  } catch (error) {
    say(error);
  } finally {
    busy = false;
  }
}

function burst(x, y, colour, count, force) {
  for (let i = 0; i < count; i++) {
    const turn = Math.random() * Math.PI * 2, speed = force * (0.3 + Math.random());
    sparks.push({ x, y, vx: Math.cos(turn) * speed, vy: Math.sin(turn) * speed, life: 1, colour });
  }
}

function speedColour(speed) {
  for (let i = 1; i < SPEEDS.length; i++) {
    const [low, a] = SPEEDS[i - 1], [high, b] = SPEEDS[i];
    if (speed <= high || i === SPEEDS.length - 1) {
      const t = Math.min(1, Math.max(0, (speed - low) / (high - low)));
      return a.map((v, k) => Math.round(v + (b[k] - v) * t)).join(",");
    }
  }
}

function advance(seconds) {
  const before = Math.floor(flight.step);
  const end = flight.path.length - 1;
  flight.step = Math.min(end, flight.step + seconds * STEPS_PER_SECOND * (fast ? 4 : 1.5));
  const now = Math.floor(flight.step);
  for (const [number, step] of flight.rings) {
    if (step > before && step <= now) {
      const [x, y] = view.level.rings[number];
      threaded.set(number, performance.now());
      burst(x, y, "255,206,110", 46, 170);
      chime(threaded.size - 1);
      words();
    }
  }
  const [x, y] = flight.path[now];
  if (Math.random() < 0.7) sparks.push({ x, y, vx: Math.random() * 24 - 12, vy: Math.random() * 24 - 12, life: 0.8, colour: "150,215,255" });
  if (now === end) {
    clip.finish();
    if (flight.end === "crashed") {
      burst(x, y, "255,140,90", 90, 260);
      crash();
      shake = calm ? 0 : 1;
    }
    const misses = view.state.launches.filter((l) => l.level === view.state.level && l.end !== "cleared").length;
    const ending = misses >= STUCK && flight.end !== "cleared" ? HINTS[view.state.level] : ENDS[flight.end];
    const last = view.state.status === "won" ? "You cleared every level. Restart to beat your launch count." : ending;
    $("message").textContent = last;
    words();
  }
}

function drawPath(path, upto, strength, width) {
  const stride = 4;
  pen.lineCap = "butt";
  pen.lineWidth = width;
  for (let i = 0; i < upto; i += stride) {
    const [x0, y0] = path[i], [x1, y1] = path[Math.min(i + stride, upto)];
    pen.strokeStyle = `rgba(${speedColour(Math.hypot(x1 - x0, y1 - y0) * STEPS_PER_SECOND / stride)},${strength})`;
    pen.beginPath();
    pen.moveTo(x0, y0);
    pen.lineTo(x1, y1);
    pen.stroke();
  }
}

function glow(x, y, radius, colour, strength) {
  const fill = pen.createRadialGradient(x, y, 0, x, y, radius);
  fill.addColorStop(0, `rgba(${colour},${strength})`);
  fill.addColorStop(1, `rgba(${colour},0)`);
  pen.fillStyle = fill;
  pen.fillRect(x - radius, y - radius, radius * 2, radius * 2);
}

function drawRing([x, y, radius], when, time) {
  const done = when !== undefined;
  const flash = done ? Math.max(0, 1 - (time - when) / 700) : 0;
  const colour = done ? "255,206,110" : "150,166,235";
  const breath = calm || done ? 1 : 0.8 + 0.2 * Math.sin(time / 500 + x);
  glow(x, y, radius * (1.7 + flash * 1.6), colour, (done ? 0.3 : 0.14) + flash * 0.5);
  for (const [r, width, strength] of [[radius, done ? 7 : 4, breath], [radius + 9 + flash * 60, 2, 0.35]]) {
    pen.strokeStyle = `rgba(${colour},${strength})`;
    pen.lineWidth = width;
    pen.beginPath();
    pen.arc(x, y, r, 0, Math.PI * 2);
    pen.stroke();
  }
}

function drawPlanets(seconds) {
  for (const body of view.level.bodies) {
    let { x, y } = body;
    if (body.orbit) {
      const o = body.orbit, turn = (o.phase + 360 * seconds / o.period) * Math.PI / 180;
      x = o.x + o.radius * Math.cos(turn);
      y = o.y - o.radius * Math.sin(turn);
    }
    if (!planets[body.look]) {
      pen.fillStyle = "#2b3160";
      pen.beginPath();
      pen.arc(x, y, body.radius, 0, Math.PI * 2);
      pen.fill();
      continue;
    }
    // The server's picture is the ball plus an atmosphere as wide again on each side.
    pen.drawImage(planets[body.look], x - body.radius * 2, y - body.radius * 2, body.radius * 4, body.radius * 4);
  }
}

function drawAim(time) {
  const [x, y] = view.level.start, turn = aim.angle * Math.PI / 180;
  for (let dot = 1; dot <= 10; dot++) {
    const drift = calm ? 0 : (time / 700) % 1;
    const reach = 22 + (dot + drift) * (9 + aim.power * 0.22);
    pen.fillStyle = `rgba(226,232,255,${1 - (dot + drift) * 0.09})`;
    pen.beginPath();
    pen.arc(x + Math.cos(turn) * reach, y - Math.sin(turn) * reach, 4, 0, Math.PI * 2);
    pen.fill();
  }
}

function drawComet(x, y) {
  glow(x, y, 60, "120,180,255", 0.75);
  glow(x, y, 17, "255,255,255", 1);
}

let past = performance.now();
function frame(time) {
  const seconds = Math.min(0.05, (time - past) / 1000);
  past = time;
  if (view) {
    if (flying()) advance(seconds);
    const step = flight ? Math.floor(flight.step) : 0;
    if (upright.matches) pen.setTransform(0, -1, 1, 0, 0, 1600);
    else pen.setTransform(1, 0, 0, 1, 0, 0);
    if (shake > 0.01) {
      pen.translate((Math.random() - 0.5) * 26 * shake, (Math.random() - 0.5) * 26 * shake);
      shake *= 0.88;
    }
    pen.globalCompositeOperation = "source-over";
    pen.fillStyle = "#070816";
    pen.fillRect(-20, -20, 1640, 940);
    if (sky.image) pen.drawImage(sky.image, 0, 0, 1600, 900);
    pen.globalCompositeOperation = "lighter";
    for (const { orbit } of view.level.bodies) {
      if (!orbit) continue;
      pen.strokeStyle = "rgba(110,124,200,0.35)";
      pen.lineWidth = 2;
      pen.beginPath();
      pen.arc(orbit.x, orbit.y, orbit.radius, 0, Math.PI * 2);
      pen.stroke();
    }
    for (const path of old) drawPath(path, path.length - 1, 0.13, 2);
    view.level.rings.forEach((ring, i) => drawRing(ring, threaded.get(i), time));
    if (flight) {
      drawPath(flight.path, step, 0.16, 20);
      drawPath(flight.path, step, 1, 4.5);
    }
    pen.globalCompositeOperation = "source-over";
    drawPlanets(step / STEPS_PER_SECOND);
    pen.globalCompositeOperation = "lighter";
    if (!flying() && !view.state.cleared) {
      drawAim(time);
      drawComet(...view.level.start);
    }
    if (flight && (flying() || view.state.cleared)) drawComet(...flight.path[step]);
    sparks = sparks.filter((s) => (s.life -= seconds * 1.4) > 0);
    for (const s of sparks) {
      s.x += s.vx * seconds;
      s.y += s.vy * seconds;
      glow(s.x, s.y, 7 * s.life + 1, s.colour, s.life);
    }
    clip.frame(canvas, `Perihelion: ${view.level.title}`, [$("rings").textContent, $("aim").textContent]);
  }
  requestAnimationFrame(frame);
}

// Short drags change the power slowly, because gentle throws need the finest aim.
const dragPower = (reach) => Math.round(Math.min(100, 100 * ((reach - 20) / 600) ** 1.6) * 10) / 10;

function point(event) {
  const box = canvas.getBoundingClientRect();
  const [x, y] = view.level.start;
  const across = (event.clientX - box.left) / box.width, down = (event.clientY - box.top) / box.height;
  const [px, py] = upright.matches ? [1600 * (1 - down), 900 * across] : [1600 * across, 900 * down];
  const dx = px - x, dy = y - py;
  const reach = Math.hypot(dx, dy);
  if (reach < 20) return;
  const angle = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360;
  aim = { angle: Math.round(angle * 10) / 10 % 360, power: dragPower(reach) };
  words();
}

canvas.addEventListener("pointerdown", (event) => {
  if (flying()) { fast = true; return; }
  if (!view || view.state.cleared) return;
  dragging = true;
  canvas.setPointerCapture(event.pointerId);
  point(event);
});
canvas.addEventListener("pointermove", (event) => { if (dragging) point(event); });
canvas.addEventListener("pointerup", () => { fast = false; if (dragging) launch(); dragging = false; });
canvas.addEventListener("pointercancel", () => { fast = dragging = false; });

async function next() {
  if (!view.state.cleared || flying()) return;
  open(await ask("/api/step", { name: "next" }));
}
async function restart() {
  open(await ask("/api/reset", {}));
}
$("next").addEventListener("click", next);
$("clip").addEventListener("click", () => { if (taken) clip.save(taken.video, taken.name); });
$("restart").addEventListener("click", restart);
$("sound").addEventListener("click", () => {
  toggle();
  $("sound").textContent = isOn() ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(isOn()));
});

const TURNS = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
addEventListener("keydown", (event) => {
  if (!view || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.target instanceof HTMLButtonElement && [" ", "Enter"].includes(event.key)) return;
  if (TURNS[event.key]) {
    const [turn, push] = TURNS[event.key], size = event.shiftKey ? 0.1 : 1;
    if (!flying() && !view.state.cleared) {
      aim.angle = Math.round((aim.angle + turn * size + 360) * 10) / 10 % 360;
      aim.power = Math.round(Math.min(100, Math.max(0, aim.power + push * size)) * 10) / 10;
      words();
    }
  } else if (event.key === " ") {
    if (flying()) fast = true;
    else if (!event.repeat) launch();
  } else if (event.key === "Enter" || event.key === "n") next();
  else if (event.key === "r") restart();
  else if (event.key === "s") $("clip").click();
  else if (event.key === "m") $("sound").click();
  else return;
  event.preventDefault();
});
addEventListener("keyup", (event) => { if (event.key === " ") fast = false; });

ask("/api/state").then(open).catch(say);
requestAnimationFrame(frame);
