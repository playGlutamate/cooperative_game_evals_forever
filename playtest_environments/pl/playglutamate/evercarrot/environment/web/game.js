// The game: bite until nothing lives, faster than it grows back. The rules are those of `evercarrot/env.py`.
import { CHANNELS, ONE, SIZE, bite, grow, living, net, oneCell } from "./field.js";
import { draw, place } from "./draw.js";

const GROWN = 100, MOUTH = 4.5, CHEW = 5, FULL = 30; // as in env.py
const PACE = 15, OPENING = 50; // steps in a second, in the game and while the first cell grows
const $ = (id) => document.getElementById(id), canvas = $("field");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const rule = net(await (await fetch("net.json")).json());

let game, sound, muted = false;
const mouth = { x: SIZE / 2 - 0.5, y: 11, radius: MOUTH, open: 1, shown: false };

function plant() {
  const field = oneCell();
  game = {
    seed: (Math.random() * 2 ** 32) >>> 0, before: field, field, clock: 0, part: 0, past: [], bites: 0, waited: 0,
    chewing: 0, over: "", crumbs: [], idle: 0, least: 999,
  };
  $("share").hidden = true;
  $("share").textContent = "Copy result";
  $("count").textContent = "";
  say("One living cell");
}

const say = (words) => { if ($("message").textContent !== words) $("message").textContent = words; };

function pass() {
  game.before = game.field;
  game.field = grow(game.field, rule, game.seed, game.clock++);
  if (game.clock <= GROWN) {
    if (game.clock === 15) say("It grows");
    if (game.clock === GROWN) say("Take a bite");
    return;
  }
  if (game.chewing) game.chewing--;
  else if (!game.over) game.waited++;
}

function count() {
  const left = living(game.field);
  $("count").textContent = `${game.bites} ${game.bites === 1 ? "bite" : "bites"}, ${left} ${left === 1 ? "cell" : "cells"} left`;
  return left;
}

function eat() {
  while (game.clock < GROWN) pass(); // somebody is hungry already
  if (game.over || game.chewing) return;
  const x = Math.round(mouth.x), y = Math.round(mouth.y);
  if (x < 0 || y < 0 || x >= SIZE || y >= SIZE) return;
  const had = game.field;
  if (game.waited) game.past.push([game.waited]);
  game.past.push([x, y]);
  game.waited = 0;
  game.field = game.before = bite(had, x, y, MOUTH);
  game.bites++;
  game.idle = 0;
  mouth.open = 0;
  const gone = crumble(had);
  const left = count();
  chomp(gone);
  game.least = Math.min(game.least, left);
  if (!left) finish(`Eaten up in ${game.bites} bites`);
  else if (game.bites >= FULL) finish("You are full. The carrot wins");
  else {
    game.chewing = CHEW;
    if (!gone) say("Only air");
    else if (left <= 6) say(left === 1 ? "One cell left. It is enough" : `${left} cells left. They are enough`);
    else if (game.bites === 1) say("It grows back");
    else say("Eat it all, before it grows back");
  }
}

function finish(words) {
  game.over = words;
  say(words);
  $("share").hidden = false;
}

/** The cells that were bitten off fly away in their own colours. */
function crumble(had) {
  let gone = 0;
  for (let k = 0; k < SIZE * SIZE; k++) {
    const i = k * CHANNELS, solid = had[i + 3] / ONE;
    if (solid < 0.1 || game.field[i + 3]) continue;
    gone++;
    if (calm.matches) continue;
    const x = k % SIZE, y = Math.floor(k / SIZE), turn = Math.atan2(y - mouth.y, x - mouth.x) + Math.random() - 0.5;
    const rgb = [0, 1, 2].map((c) => Math.round(255 * Math.max(0, Math.min(1, had[i + c] / ONE / Math.min(1, solid)))));
    game.crumbs.push({
      x: x + 0.2, y: y + 0.2, dx: Math.cos(turn) * (3 + Math.random() * 7), dy: Math.sin(turn) * 6 - 5 * Math.random(),
      size: 0.3 + Math.random() * 0.4, life: 1, colour: `rgb(${rgb.join(" ")})`,
    });
  }
  return gone;
}

function chomp(gone) {
  if (muted) return;
  try {
    sound ??= new AudioContext();
    const length = 0.09, noise = sound.createBuffer(1, sound.sampleRate * length, sound.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 2;
    for (const [later, pitch] of gone ? [[0, 1500], [0.06, 900]] : [[0, 300]]) {
      const from = sound.createBufferSource(), filter = sound.createBiquadFilter(), loud = sound.createGain();
      from.buffer = noise;
      filter.type = "bandpass";
      filter.frequency.value = pitch + Math.random() * 300;
      loud.gain.value = gone ? 0.5 : 0.15;
      from.connect(filter).connect(loud).connect(sound.destination);
      from.start(sound.currentTime + later);
    }
  } catch { /* without sound it is the same game */ }
}

let last = performance.now();
function frame(time) {
  const passed = Math.min(0.1, (time - last) / 1000);
  last = time;
  game.part += passed * (game.clock < GROWN ? OPENING : PACE);
  while (game.part >= 1) {
    game.part--;
    pass();
  }
  if (game.bites && !game.over) {
    const left = count();
    if (!left && !game.over) finish(`Eaten up in ${game.bites} bites`);
  }
  game.idle += passed;
  mouth.open = Math.min(1, mouth.open + passed * 6);
  for (const k of game.crumbs) {
    k.x += k.dx * passed;
    k.y += k.dy * passed;
    k.dy += 22 * passed;
    k.life -= passed * 1.6;
  }
  game.crumbs = game.crumbs.filter((k) => k.life > 0);
  const waiting = !game.bites && game.clock >= GROWN && !mouth.shown;
  draw(canvas, game.before, game.field, game.clock ? game.part : 1, {
    inside: $("inside").getAttribute("aria-pressed") === "true",
    mouth: mouth.shown && !game.over ? mouth : undefined,
    crumbs: game.crumbs,
    hint: waiting ? 0.55 + 0.4 * Math.sin(time / 260) : 0,
  });
  requestAnimationFrame(frame);
}

function size() {
  const sharp = Math.min(2, devicePixelRatio || 1);
  canvas.width = Math.round(innerWidth * sharp);
  canvas.height = Math.round(innerHeight * sharp);
}

function aim(event) {
  const at = place(canvas), sharp = canvas.width / innerWidth;
  mouth.x = (event.clientX * sharp - at.left) / at.cell - 0.5;
  mouth.y = (event.clientY * sharp - at.top) / at.cell - 0.5;
  mouth.shown = true;
}

canvas.addEventListener("pointermove", aim);
canvas.addEventListener("pointerdown", (event) => { aim(event); eat(); });
canvas.addEventListener("pointerleave", () => { mouth.shown = false; });
addEventListener("keydown", (event) => {
  if (event.target instanceof HTMLButtonElement && (event.key === " " || event.key === "Enter")) return;
  const way = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[event.key];
  if (way) {
    mouth.x = Math.max(0, Math.min(SIZE - 1, Math.round(mouth.x) + way[0]));
    mouth.y = Math.max(0, Math.min(SIZE - 1, Math.round(mouth.y) + way[1]));
    mouth.shown = true;
  } else if (event.key === " " || event.key === "Enter") {
    mouth.shown = true;
    if (!event.repeat) eat();
  } else return;
  event.preventDefault();
});
for (const id of ["inside", "sound"]) {
  $(id).addEventListener("click", () => {
    const on = $(id).getAttribute("aria-pressed") !== "true";
    $(id).setAttribute("aria-pressed", String(on));
    if (id === "sound") muted = !on;
    else say(on ? "Three of the eight numbers that every cell keeps to itself" : "");
  });
}
$("again").addEventListener("click", plant);
$("share").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(`Evercarrot: ${game.over}.`);
    $("share").textContent = "Copied";
  } catch { $("share").textContent = `${game.over}.`; }
});
addEventListener("resize", size);
size();
plant();
window.evercarrot = () => ({ ...game, living: living(game.field), mouth }); // for the tests
requestAnimationFrame(frame);
