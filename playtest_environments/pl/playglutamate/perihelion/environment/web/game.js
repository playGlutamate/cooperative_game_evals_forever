// Plays the game in a canvas. The server flies every comet; this page aims, shows the flight and makes the sound.
import * as clip from "./clip.js";
import { copy, keep, link, load, share, shareText, streak, today, untilNext } from "./daily.js";
import { nearMiss, place, preview } from "./fall.js";
import * as shelf from "./levels.js";
import * as maker from "./maker.js";
import { chime, crash, isOn, launch as whoosh, toggle } from "./sound.js";

const STEPS_PER_SECOND = 120;
const SPEEDS = [[80, [92, 84, 255]], [220, [64, 178, 255]], [360, [120, 255, 226]], [500, [255, 226, 130]], [700, [255, 132, 92]]];
const ENDS = {
  crashed: "Crashed. Drag to try again.",
  lost: "Lost in deep space. Try again.",
  faded: "The comet burned out. Try again.",
  cleared: "Every ring threaded!",
};
// After this many misses on one level, a miss comes with a hint. It is true of that very throw.
const STUCK = 4;
const WON = {
  daily: "You cleared every level! More: tap Daily or Levels.",
  plain: "You cleared every level! Restart to beat your launch count.",
};
const TAP = 30; // Shorter drags than this are taps.
const $ = (id) => document.getElementById(id);
const canvas = $("game");
const pen = canvas.getContext("2d");
const upright = matchMedia("(max-aspect-ratio: 1/1)");
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

let view, sky, planets = {};
let day = null; // While the daily level is open: { date, number, played }.
let guest = null; // While a player's level is open: { id or text, by, proven, played }.
let made = null; // While you make a level: what is in it. Then `guest` holds its text.
let chosen = null; // The thing in it that you touched last.
let moving = false; // Whether it follows your finger.
let trail = null; // Your last flight, { path, same }, to lay rings on. `same` is false once a planet has moved.
let hasMore = false; // The plain game's own server has only its three levels.
let aim = { angle: 0, power: 50 };
let flight = null; // { path, rings, end, step, stop, near }
let old = []; // Paths of earlier launches on this level.
let threaded = new Map(); // Ring number to the time it was threaded, for its flash.
let sparks = [];
let taken = null; // The last flight as a video, with its name.
let from = null; // Where the finger or mouse went down.
let finger = null; // Which one it was. A second finger changes nothing.
let kept = aim; // The aim before a drag, in case it is cancelled.
let shake = 0, dragging = false, fast = false;
let answered = Promise.resolve(); // Settles when the server has answered the last launch.
let waiting = false;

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

function loadPlanet(look) {
  planets[look] = null;
  picture(`/planet/${look}.png`).then((image) => { planets[look] = image; }).catch(say);
}

function open(next, daily = null, shared = null, making = null) {
  // Space throws now, and no longer presses the button that opened this level.
  if (!$("shelf").open && document.activeElement instanceof HTMLButtonElement) document.activeElement.blur();
  clip.drop();
  taken = null;
  day = daily;
  guest = shared;
  made = making;
  chosen = null;
  document.body.classList.toggle("making", made !== null);
  view = next;
  // The level can be played at once. Its pictures appear as they arrive.
  if (sky?.level !== next.state.level) {
    sky = { level: next.state.level, image: null };
    const wanted = sky;
    picture(`/sky/${next.state.level}.png`).then((image) => { wanted.image = image; }).catch(say);
  }
  for (const { look } of next.level.bodies) {
    if (look in planets) continue;
    loadPlanet(look);
  }
  const { angle, power } = next.first ?? next.state;
  aim = { angle, power };
  flight = null;
  old = [];
  threaded = new Map();
  $("message").textContent = next.first
    ? "Tap the comet to throw it." : "Drag anywhere to aim. Let go to throw.";
  words();
}

// The most rings that one flight has threaded on this level.
function best() {
  const { launches, level } = view.state;
  return Math.max(0, ...launches.filter((l) => l.level === level).map((l) => l.rings.length));
}

// Another level in the same form as the server's own state. Its sky is one of the three that are drawn already.
function stateOf({ number, played }) {
  const level = 1 + number % 3;
  const launches = played.launches.map((count) => ({ level, rings: Array(count).fill(0), end: "" }));
  return { level, launches, cleared: played.won !== null, status: "playing" };
}

async function openDaily() {
  remember("#daily");
  $("message").textContent = "Loading today's level";
  const { date, number, level, first } = await ask(`/api/daily?date=${today()}`);
  const daily = { date, number, played: load(date) };
  open({ state: { ...stateOf(daily), ...first }, level, first: null }, daily);
  $("message").textContent = `Everybody gets this level today. Thread all ${level.rings.length} rings!`;
  words();
  if (!daily.played.won) return;
  // Solved already: show the winning flight again.
  const flown = await ask("/api/daily", { date, ...daily.played.won });
  if (day !== daily) return;
  const stop = flown.path.length - 1;
  aim = daily.played.won;
  flight = { ...flown, step: stop, stop, near: null };
  threaded = new Map(flown.rings.map(([ring]) => [ring, -Infinity]));
  $("message").textContent = solved();
  words();
}

async function throwDaily(thrown) {
  const { date, played } = day, flown = await ask("/api/daily", { date, ...thrown });
  played.launches.push(flown.rings.length);
  if (flown.end === "cleared") played.won = thrown;
  keep(date, played);
  return { flight: flown, state: stateOf(day), level: view.level };
}

async function openGuest(id) {
  const { levels } = await ask("/api/levels"), number = levels.findIndex((l) => l.id === id), found = levels[number];
  if (!found?.level) throw new Error(found ? `${found.file}: ${found.error}` : "There is no such level here.");
  remember(`#level=${id}`);
  const after = levels.slice(number + 1).find((l) => l.level)?.id;
  const shared = { id, by: found.by, proven: found.proven, after, number, played: { launches: [], won: null } };
  open({ state: { ...stateOf(shared), ...found.first }, level: found.level, first: null }, null, shared);
  $("message").textContent = "Tap the comet to throw it, or drag anywhere to aim.";
}

async function throwGuest(thrown) {
  const shared = guest, { id, played } = shared, flown = await ask("/api/levels", { ...which(shared), ...thrown });
  played.launches.push(flown.rings.length);
  if (flown.end === "cleared") {
    played.won = thrown;
    if (id) shelf.keep(id, played.launches.length);
  }
  return { flight: flown, state: stateOf(shared), level: view.level };
}

// How the server knows a player's level: by its name on the shelf, or by its whole text.
const which = ({ id, text }) => (id ? { id } : { text });

// A level that somebody made on the page and sent as a link. Nobody but the server's reader has looked at it.
async function openMade(hash) {
  const { text, launches, found } = await maker.fromLink(hash, (text) => ask("/api/made", { text }));
  remember(hash);
  const shared = { id: null, text, hash, by: found.by, proven: found.proven, toBeat: launches, number: 1, played: { launches: [], won: null } };
  open({ state: { ...stateOf(shared), ...found.first }, level: found.level, first: null }, null, shared);
  $("message").textContent = maker.invitation(found.by, found.proven, launches);
}

const NEW = "Throw, then lay the rings on the trail. Drag planets, rings and the comet to move them.";
function openMaker(start) {
  trail = null;
  remember("#make");
  const shared = { id: null, text: "", by: "you", proven: false, number: 1, played: { launches: [], won: null } };
  open({ state: { ...stateOf(shared), ...(start.first ?? { angle: 0, power: 50 }) }, level: maker.toLevel(start, "Your level"), first: null }, null, shared, start);
  renew(true);
  $("message").textContent = NEW;
}

// After every change the level has to be won again. A ring changes no flight, so the trail stays true.
function changed(kind) {
  maker.saveDraft(made);
  renew(kind === "ring");
}

function renew(sameFlight) {
  if (flight) trail = { path: flight.path.slice(0, flight.stop + 1), same: true };
  if (trail && !sameFlight) trail.same = false;
  guest.text = maker.toText(made, { title: "Your level", by: "you" });
  guest.played = { launches: [], won: null };
  view = { state: stateOf(guest), level: maker.toLevel(made, "Your level"), first: null };
  flight = null;
  taken = null;
  clip.drop();
  old = [];
  threaded = new Map();
  for (const { look } of view.level.bodies) if (!(look in planets)) loadPlanet(look);
  words();
}

function wonGuest() {
  const { id, proven, played, toBeat, by } = guest, count = played.launches.length;
  if (made) return `You won your own level in ${shelf.launchesText(count)}. Now share it!`;
  if (toBeat) {
    const end = count < toBeat ? ` You beat ${by}'s ${toBeat}!` : count === toBeat ? ` As good as ${by}.` : ` ${by} needed ${toBeat}.`;
    return `Won in ${shelf.launchesText(count)}!${end}`;
  }
  const best = shelf.record(id) ?? count;
  if (id && !proven) return `You won it! Add this line to your file: win angle=${played.won.angle} power=${played.won.power}`;
  return `Won in ${shelf.launchesText(count)}!${best < count ? ` Your best is ${best}.` : ""}`;
}

// The address says which level is open, so that reloading the page opens it again.
// On the site the game sits in a frame, and people copy the address of the page around it.
function remember(hash) {
  for (const page of new Set([window, parent])) {
    try {
      page.history.replaceState(null, "", hash || page.location.pathname + page.location.search);
    } catch { /* Another site's page, or a sealed frame. The level opens all the same. */ }
  }
}

function solved() {
  const count = day.played.launches.length, days = streak(day.date);
  const row = days > 1 ? ` ${days} days in a row.` : "";
  return `Solved in ${count} ${count === 1 ? "launch" : "launches"}!${row} Next level in ${untilNext()}.`;
}

function words() {
  const { state, level } = view;
  const count = state.launches.filter((l) => l.level === state.level).length;
  const signed = aim.angle > 180 ? aim.angle - 360 : aim.angle;
  $("title").textContent = day ? `Daily ${day.number}` : level.title;
  const shown = count && !flying() ? `, best ${best()}` : "";
  const where = day || guest ? "Launch" : `Level ${state.level}/${level.count}, launch`;
  $("progress").textContent = `${where} ${count}${shown}`;
  $("by").hidden = !guest || made !== null;
  $("by").textContent = guest ? `by ${guest.by}${guest.id ? "" : ", unchecked"}` : "";
  $("rings").textContent = `${threaded.size} / ${level.rings.length} rings`;
  $("aim").textContent = `${signed.toFixed(1)}° at power ${aim.power.toFixed(1)}`;
  $("clip").hidden = taken === null || flying() || made !== null;
  $("next").hidden = !(state.cleared && !flying() && hasNext());
  $("reply").hidden = !guest?.hash || !state.cleared || flying();
  $("share").hidden = !day || !state.cleared || flying();
  $("restart").hidden = Boolean(day) || (made !== null && !view.state.cleared);
  $("sound").hidden = made !== null;
  $("daily").hidden = !hasMore || Boolean(day) || made !== null;
  $("levels").hidden = !hasMore;
  for (const tool of document.querySelectorAll(".tool")) tool.hidden = made === null;
  if (!made) return;
  $("smaller").disabled = $("larger").disabled = !chosen || chosen.kind === "start";
  $("remove").disabled = !maker.canRemove(made, chosen);
  $("send").disabled = guest.played.won === null || flying();
}

const hasNext = () => (guest ? Boolean(guest.after) : !day && view.state.level < view.level.count);

const flying = () => flight !== null && flight.step < flight.stop;

// A comet that missed can circle for long. Stop soon after the last thing worth seeing.
function lastStep({ path, rings, end }, near) {
  const over = path.length - 1;
  if (end === "cleared" || (guest && !guest.proven)) return over; // Who writes a level wants to see it all.
  const worth = Math.max(near?.step ?? 0, ...rings.map(([, step]) => step));
  return Math.min(over, worth + 2 * STEPS_PER_SECOND);
}

async function launch() {
  if (waiting || flying() || view.state.cleared) return;
  const thrown = aim, { first } = view;
  // The server gives the same flight, so there is no need to wait for it.
  const ready = first && first.angle === thrown.angle && first.power === thrown.power;
  waiting = true;
  try {
    await answered;
    const playing = view.level;
    if (ready) begin(first, thrown);
    const request = day ? throwDaily(thrown) : guest ? throwGuest(thrown) : ask("/api/step", { name: "launch", args: thrown });
    const asked = request.then((result) => {
      if (view.level !== playing) return; // Another level was opened in the meantime.
      if (!ready) begin(result.flight, thrown);
      view = { state: result.state, level: result.level };
      words();
    });
    answered = asked.catch(say);
    if (!ready) await answered;
  } finally {
    waiting = false;
  }
}

function begin(flown, { angle, power }) {
  if (flight) old = [...old.slice(-3), flight.path.slice(0, flight.stop + 1)];
  const near = nearMiss(view.level, flown);
  flight = { ...flown, step: 0, near, stop: lastStep(flown, near) };
  const { launches, level } = view.state; // Without this throw, which the state does not have yet.
  const stuck = launches.filter((l) => l.level === level).length + 1 >= STUCK;
  if (hasMore && stuck && flown.end !== "cleared") flight.hint = askHint(flown);
  threaded = new Map();
  trail = null;
  $("message").textContent = "";
  taken = null;
  const name = `perihelion-${view.level.title.toLowerCase().replaceAll(" ", "-")}-${angle}-${power}`;
  clip.start((video) => { taken = { video, name }; words(); });
  whoosh(power);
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
  const end = flight.stop;
  const [cx, cy] = flight.path[before];
  const outside = cx < -60 || cx > 1660 || cy < -60 || cy > 960;
  flight.step = Math.min(end, flight.step + seconds * STEPS_PER_SECOND * (fast || outside ? 5 : 1.5));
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
    const whole = end === flight.path.length - 1;
    if (flight.end === "crashed" && whole) {
      burst(x, y, "255,140,90", 90, 260);
      crash();
      shake = calm ? 0 : 1;
    }
    const other = day ? solved : guest ? wonGuest : null;
    const ending = other && flight.end === "cleared" ? other() : verdict(whole);
    const last = view.state.status === "won" ? WON[hasMore ? "daily" : "plain"] : ending;
    $("message").textContent = last;
    words();
    // It was asked for when the comet left, so there is nothing to wait for.
    const missed = flight;
    flight.hint?.then((hint) => {
      if (hint && flight === missed && !dragging) $("message").textContent = hint.includes("very close") ? hint : `${closeCall()}${hint}`;
    });
  }
}

function closeCall() {
  const miss = flight.near?.miss ?? Infinity;
  return miss < 12 ? "By a hair! " : miss < 60 ? "So close! " : "";
}

// Resolves to words that are true of this very throw, or to nothing.
async function askHint({ angle, power }) {
  const where = day ? { date: day.date } : guest ? which(guest) : { level: view.state.level };
  return ask("/api/hint", { angle, power, ...where }).then(({ hint }) => hint, () => "");
}

function verdict(whole) {
  if (flight.end === "cleared") return ENDS.cleared;
  const miss = flight.near?.miss ?? Infinity;
  if (miss < 12) return "Missed a ring by a hair! Drag anywhere to try again.";
  if (miss < 60) return "So close to one more ring! Drag to try again.";
  return whole ? ENDS[flight.end] : "Not this time. Drag to try again.";
}

// After a miss, a line from the comet's nearest point to the ring it should have threaded.
function drawNearMiss() {
  const { miss, step, ring } = flight.near;
  if (miss > 400) return;
  const [x, y] = flight.path[step], [rx, ry] = view.level.rings[ring];
  glow(x, y, 26, "255,140,90", 0.8);
  pen.strokeStyle = "rgba(255,140,90,0.9)";
  pen.lineWidth = 3;
  pen.setLineDash([6, 6]);
  pen.beginPath();
  pen.moveTo(x, y);
  pen.lineTo(rx, ry);
  pen.stroke();
  pen.setLineDash([]);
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
    const [x, y] = place(body, seconds);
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

// Above or below the comet as you see it, whichever is further from rings and planets, and inside the picture.
function labelSide() {
  const [x, y] = view.level.start, turned = upright.matches;
  const things = [...view.level.rings, ...view.level.bodies.map((b) => [...place(b, 0), b.radius])];
  const room = (offset) => {
    const spots = [-120, 0, 120].map((along) => (turned ? [x - offset, y + along] : [x + along, y + offset]));
    if (spots.some(([a, b]) => a < 20 || a > 1580 || b < 20 || b > 880)) return -Infinity;
    // The title is at the top left, the message at the bottom left.
    if (!turned && spots.some(([a, b]) => (a < 480 && b < 170) || (a < 700 && b > 770))) return -Infinity;
    return Math.min(...spots.flatMap(([a, b]) => things.map(([c, d, r]) => Math.hypot(a - c, b - d) - r)));
  };
  const [below, above] = turned ? [100, -75] : [95, -70];
  return room(below) >= room(above) ? below : above;
}

function drawAim(time) {
  const path = preview(view.level, aim, 1.5), gap = 11;
  const drift = calm ? 0 : Math.floor((time / 60) % gap);
  for (let step = 12 + drift; step < path.length; step += gap) {
    const [x, y] = path[step], left = 1 - step / path.length;
    pen.fillStyle = `rgba(226,232,255,${0.15 + 0.85 * left})`;
    pen.beginPath();
    pen.arc(x, y, 2.5 + 2.5 * left, 0, Math.PI * 2);
    pen.fill();
  }
  if (flight || dragging) return;
  // Nobody has thrown yet: show where to touch.
  const wave = calm ? 0.4 : (time / 1300) % 1;
  pen.strokeStyle = `rgba(255,206,110,${1 - wave})`;
  pen.lineWidth = 5;
  pen.beginPath();
  pen.arc(...view.level.start, 26 + 60 * wave, 0, Math.PI * 2);
  pen.stroke();
  pen.save();
  pen.translate(...view.level.start);
  if (upright.matches) pen.rotate(Math.PI / 2);
  pen.font = `600 ${upright.matches ? 46 : 30}px "Avenir Next", "Segoe UI", system-ui, sans-serif`;
  pen.textAlign = "center";
  pen.fillStyle = "#ffce6e";
  pen.fillText("Tap to throw", 0, labelSide());
  pen.restore();
}

function drawChoice() {
  const [x, y, radius] = maker.where(made, chosen);
  pen.strokeStyle = "#ffffff";
  pen.lineWidth = 3;
  pen.setLineDash([12, 9]);
  pen.beginPath();
  pen.arc(x, y, radius + 16, 0, Math.PI * 2);
  pen.stroke();
  pen.setLineDash([]);
}

// Points to a comet that has left the picture.
function drawArrow(x, y) {
  const edge = 34, cx = Math.min(1600 - edge, Math.max(edge, x)), cy = Math.min(900 - edge, Math.max(edge, y));
  if (x >= 0 && x <= 1600 && y >= 0 && y <= 900) return;
  glow(cx, cy, 60, "120,180,255", 0.6);
  pen.save();
  pen.translate(cx, cy);
  pen.rotate(Math.atan2(y - cy, x - cx));
  pen.fillStyle = "#ffffff";
  pen.beginPath();
  pen.moveTo(24, 0);
  pen.lineTo(-12, 17);
  pen.lineTo(-12, -17);
  pen.fill();
  pen.restore();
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
    if (made && trail) drawPath(trail.path, trail.path.length - 1, trail.same ? 0.6 : 0.16, trail.same ? 3.5 : 2);
    view.level.rings.forEach((ring, i) => drawRing(ring, threaded.get(i), time));
    if (flight) {
      drawPath(flight.path, step, 0.16, 20);
      drawPath(flight.path, step, 1, 4.5);
    }
    if (flight && !flying() && !dragging && !view.state.cleared && flight.near) drawNearMiss();
    pen.globalCompositeOperation = "source-over";
    drawPlanets(dragging ? 0 : step / STEPS_PER_SECOND);
    pen.globalCompositeOperation = "lighter";
    if (!flying() && !view.state.cleared) {
      drawAim(time);
      drawComet(...view.level.start);
    }
    if (made && chosen && !flying()) drawChoice();
    if (flight && (flying() || view.state.cleared)) drawComet(...flight.path[step]);
    if (flying()) drawArrow(...flight.path[step]);
    sparks = sparks.filter((s) => (s.life -= seconds * 1.4) > 0);
    for (const s of sparks) {
      s.x += s.vx * seconds;
      s.y += s.vy * seconds;
      glow(s.x, s.y, 7 * s.life + 1, s.colour, s.life);
    }
    clip.frame(canvas, `Perihelion: ${$("title").textContent}`, [$("rings").textContent, $("aim").textContent]);
  }
  requestAnimationFrame(frame);
}

// Short drags change the power slowly, because gentle throws need the finest aim.
const dragPower = (reach) => Math.round(Math.min(100, 100 * ((reach - 20) / 600) ** 1.6) * 10) / 10;

function scenePoint(event) {
  const box = canvas.getBoundingClientRect();
  const across = (event.clientX - box.left) / box.width, down = (event.clientY - box.top) / box.height;
  return upright.matches ? [1600 * (1 - down), 900 * across] : [1600 * across, 900 * down];
}

// The aim follows the drag from wherever it began, so that a thumb does not have to cover the comet.
function drag(event) {
  const [x, y] = scenePoint(event), dx = x - from[0], dy = from[1] - y, reach = Math.hypot(dx, dy);
  if (!dragging && reach < TAP) return;
  if (flying()) {
    // A new throw may begin before the last one is over, unless that one wins.
    if (flight.end === "cleared") return;
    flight.stop = Math.floor(flight.step);
    clip.drop();
  }
  dragging = true;
  fast = false;
  const angle = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360;
  aim = { angle: Math.round(angle * 10) / 10 % 360, power: reach < TAP ? 0 : dragPower(reach) };
  $("message").textContent = reach < TAP ? "Let go here to cancel." : "";
  words();
}

// While you make a level, a drag that begins on a thing moves it, and any other drag throws.
function moveThing(event) {
  const [x, y] = scenePoint(event);
  if (!moving && Math.hypot(x - from[0], y - from[1]) < TAP / 2) return;
  if (!moving) moving = true;
  maker.move(made, chosen, x + chosen.grip[0], y + chosen.grip[1]);
  changed(chosen.kind);
  $("message").textContent = "";
}

canvas.addEventListener("pointerdown", (event) => {
  if (from) return;
  finger = event.pointerId;
  if (made) {
    const [x, y] = scenePoint(event), thing = maker.hit(made, x, y);
    chosen = thing && { kind: thing.kind, n: thing.n, grip: [thing.at[0] - x, thing.at[1] - y] };
    if (chosen) {
      from = [x, y];
      kept = aim;
      canvas.setPointerCapture(event.pointerId);
      words();
      return;
    }
    words();
  }
  if (!view || (view.state.cleared && !flying())) return;
  from = scenePoint(event);
  kept = aim;
  fast = flying();
  canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener("pointermove", (event) => { if (from && event.pointerId === finger) (made && chosen ? moveThing : drag)(event); });
canvas.addEventListener("pointerup", (event) => {
  if (!from || event.pointerId !== finger) return;
  if (made && chosen) {
    const tapped = !moving && chosen.kind === "start";
    from = null;
    moving = false;
    if (tapped) launch();
    return;
  }
  const [x, y] = scenePoint(event), [sx, sy] = view.level.start;
  const tapped = !dragging && !fast && Math.hypot(x - sx, y - sy) < 120;
  const thrown = dragging && Math.hypot(x - from[0], y - from[1]) >= TAP;
  if (dragging && !thrown) {
    aim = kept;
    $("message").textContent = "Drag anywhere to aim. Let go to throw.";
    words();
  }
  from = null;
  fast = dragging = false;
  if (tapped || thrown) launch();
});
canvas.addEventListener("pointercancel", (event) => {
  if (event.pointerId !== finger) return;
  from = null; fast = dragging = moving = false;
});

async function next() {
  if (!view.state.cleared || flying() || !hasNext()) return;
  if (guest) await openGuest(guest.after);
  else open(await ask("/api/step", { name: "next" }));
}
async function restart() {
  if (day) return;
  if (made) {
    if (view.state.cleared && !flying()) renew(true); // The same level, to win it in fewer launches.
    return;
  }
  if (guest?.hash) await openMade(guest.hash);
  else if (guest) await openGuest(guest.id);
  else open(await ask("/api/reset", {}));
}
$("next").addEventListener("click", () => next().catch(say));
$("clip").addEventListener("click", () => { if (taken) clip.save(taken.video, taken.name); });
$("restart").addEventListener("click", () => restart().catch(say));
$("daily").addEventListener("click", () => openDaily().catch(say));
async function openOwn() {
  open(await ask("/api/state"));
  remember("");
}
$("levels").addEventListener("click", async () => {
  try {
    const { levels } = await ask("/api/levels");
    const from = guest && !made ? view.level : levels.find((l) => l.level)?.level ?? view.level, draft = maker.loadDraft();
    const makers = [["Make your own", `Start from ${from.title}`, () => openMaker(maker.fromLevel(from))]];
    if (draft) makers.unshift(["Your draft", "Go on where you were", () => openMaker(draft)]);
    shelf.show($("shelf"), levels, guest?.id, (id) => (id ? openGuest(id) : openOwn()).catch(say), makers);
  } catch (error) {
    say(error);
  }
});
function change(make) {
  if (!made || flying()) return;
  const before = chosen;
  make();
  changed((chosen ?? before)?.kind);
  $("message").textContent = NEW;
}
for (const kind of ["planet", "moon", "ring"]) {
  $(`add-${kind}`).addEventListener("click", () => change(() => {
    const added = maker.add(made, kind, chosen);
    if (added) chosen = added;
  }));
}
$("smaller").addEventListener("click", () => change(() => maker.resize(made, chosen, -1)));
$("larger").addEventListener("click", () => change(() => maker.resize(made, chosen, 1)));
$("remove").addEventListener("click", () => change(() => { maker.remove(made, chosen); chosen = null; }));
// One link becomes two: a level of your own that begins as the one you have just won.
$("reply").addEventListener("click", () => openMaker(maker.fromLevel(view.level)));
$("send").addEventListener("click", () => {
  $("sending-title").textContent = `You won it in ${shelf.launchesText(guest.played.launches.length)}`;
  $("sent").textContent = "";
  $("for-good").href = `${shelf.DESIGN}#share-it`;
  $("sending").showModal();
});
async function copyMade(asLink) {
  const title = $("made-title").value.trim(), by = $("made-by").value.trim(), { won, launches } = guest.played;
  try {
    if (!title || !by) throw new Error("Give the level a name, and yourself one too.");
    if (!/^[a-z\d]+(-[a-z\d]+)*$/i.test(by)) throw new Error("Your name can have letters from a to z, digits, and hyphens in between.");
    const text = maker.toText(made, { title, by, win: won });
    await ask("/api/made", { text }); // The same reader that your friend's page will ask.
    const { href } = levelPage();
    const copied = await copy(asLink ? href.split("#")[0] + maker.pack(text, launches.length) : `${text}\n`);
    if (!copied) return;
    const here = asLink && ["127.0.0.1", "localhost"].includes(levelPage().hostname);
    $("sent").textContent = here ? "Copied. This game runs on your own computer, so the link opens only here." : "Copied. Paste it into a chat.";
    if (!asLink) $("sent").textContent = "Copied. Paste it into a text file.";
  } catch (error) {
    $("sent").textContent = error.message.replace(/^line \d+: /, "");
  }
}
// The page that people see in the address bar: on the site, the one around this frame.
function levelPage() {
  try {
    return parent.location.href.startsWith("http") ? parent.location : location;
  } catch {
    return location;
  }
}
$("copy-link").addEventListener("click", () => copyMade(true));
$("copy-text").addEventListener("click", () => copyMade(false));
$("share").addEventListener("click", async () => {
  const { number, date, played } = day, rings = view.level.rings.length;
  const text = shareText({ number, rings, launches: played.launches, streak: streak(date), url: link() });
  $("message").textContent = (await share(text)) || solved();
});
// Somebody who left the page open gets the new level when they come back to it.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && day && day.date !== today() && !flying()) openDaily().catch(say);
});
$("sound").addEventListener("click", () => {
  toggle();
  $("sound").textContent = isOn() ? "Sound" : "Muted";
  $("sound").setAttribute("aria-pressed", String(isOn()));
});

const TURNS = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
addEventListener("keydown", (event) => {
  if (!view || $("shelf").open || $("sending").open || event.ctrlKey || event.metaKey || event.altKey) return;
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
  } else if (event.key === "Enter" || event.key === "n") next().catch(say);
  else if (event.key === "r") restart().catch(say);
  else if (event.key === "s") $("clip").click();
  else if (event.key === "m") $("sound").click();
  else return;
  event.preventDefault();
});
addEventListener("keyup", (event) => { if (event.key === " ") fast = false; });

// A link ends in #daily, #level=<id>, #make, or #made= and a whole level. On the site the game sits in a frame, so the page around it has the link.
function wanted() {
  try {
    return location.hash || parent.location.hash;
  } catch {
    return ""; // Another site's page is around this one, and its address is none of our business.
  }
}
function follow(link) {
  if (link === "#daily") return openDaily();
  if (link.startsWith("#made=")) return openMade(link);
  if (link === "#make" && maker.loadDraft()) return openMaker(maker.loadDraft());
  if (link.startsWith("#level=")) return openGuest(link.slice("#level=".length).replaceAll("%2F", "/"));
}
ask("/api/state").then((next) => {
  hasMore = next.daily === true;
  open(next);
  if (!hasMore) return;
  // Somebody may paste a second link into the same tab. `remember` changes the address without this event.
  for (const page of new Set([window, parent])) {
    try {
      page.addEventListener("hashchange", () => Promise.resolve(follow(page.location.hash)).catch(say));
    } catch { /* Another site's page. */ }
  }
  return follow(wanted());
}).catch(say);
requestAnimationFrame(frame);
