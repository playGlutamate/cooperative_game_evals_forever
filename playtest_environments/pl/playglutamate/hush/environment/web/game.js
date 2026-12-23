// Input, playback and what the crew knows. The Python server owns the rules; this page sends orders and draws states.
import { drawState, loadSprites } from "./render.js";
import { mute, play as sound, wake } from "./sound.js";

const DELTAS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const KEYS = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" };
const GEARS = { 1: "silent", 2: "cruise", 3: "sprint" };
const STEPS = { silent: 1, cruise: 3, sprint: 5 };
const COST = { silent: 0, cruise: 1, sprint: 3 };
const LOUDNESS = { silent: 2, cruise: 6, sprint: 10, ping: 10, winch: 16, decoy: 16 };
const PING_RADIUS = 4;
const DECOY_RANGE = 8;
const ROUND_MS = 1700;
const READ_MS = 2300;
const SPEAK_MS = 420;
const REFUSED_MS = 900;

const $ = (selector) => document.querySelector(selector);
const canvas = $("#cave");
const ctx = canvas.getContext("2d");
const news = $("#news");
const cards = Object.fromEntries([...document.querySelectorAll("article")].map((a) => [a.dataset.station, a]));
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

let tile = 48;
let shown = null; // The state on screen.
let round = null; // { start, length } while the last round plays out.
let crew = null; // What the crew knows, or null to show everything.
let view = null; // The server's last answer.
let gear = "cruise";
let shot = null;
let course = [];
let refused = null; // { from, to, start } after a step into rock.
let hint = ""; // Why the last key did nothing.
let busy = true;
let history = [];
let run = 0; // Counts up to cancel a playback that is no longer wanted.

const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const same = (a, b) => a[0] === b[0] && a[1] === b[1];

async function api(path, body) {
  const response = await fetch(`api/${path}`, body && { method: "POST", body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function draw(now) {
  if (shown) {
    const clock = stillness.matches ? 0 : now / 1000;
    const t = round ? Math.min(1, (now - round.start) / round.length) : 1;
    drawState(ctx, shown, {}, { tile, clock, t, crew, course: crew ? cells() : [], reach: crew && !busy ? reach() : [], refused: knock(now) });
  }
  requestAnimationFrame(draw);
}

const sideOf = ([x]) => (x / shown.grid[0].length) * 1.6 - 0.8;

/** The round as it sounds, in step with the picture. The crew gets no hint of a beast that it cannot hear. */
function score(state, length) {
  const at = (part) => ({ delay: (length * part) / 1000 });
  const here = sideOf(state.sub);
  const steps = state.sub_path.length - 1;
  if (steps) sound("engine", { ...at(0), side: here, steps });
  for (const { source, at: cell } of state.sounds) {
    if (source === "decoy") sound("decoy", { ...at(0.05), side: sideOf(cell) });
    if (source === "winch") sound("winch", { ...at(0.3), side: sideOf(cell) });
    if (source === "bump") sound("bump", { ...at(0.36), side: here });
  }
  if (state.events.includes("wakes")) sound("wakes", { ...at(0.6), side: crew ? 0 : sideOf(state.beast) });
  if (state.events.includes("bite")) sound("bite", { ...at(0.93), side: here });
  if (state.status === "won") sound("escape", at(0.8));
  if (state.status === "lost") sound("lost", at(1));
  if (state.status !== "playing") return;
  if (crew) {
    if (state.ran === "silent") sound("breath", { ...at(1), side: sideOf(state.beast) - here });
  } else if (state.mood === "hunting") {
    const far = Math.abs(state.beast[0] - state.sub[0]) + Math.abs(state.beast[1] - state.sub[1]);
    const loud = Math.max(0.15, 1 - far / 16);
    for (let beat = 0.1; beat < 1; beat += far < 6 ? 0.28 : 0.45) sound("heart", { ...at(beat), loud });
  }
}

function knock(now) {
  const age = refused ? (now - refused.start) / REFUSED_MS : 1;
  return age < 1 ? { ...refused, age: Math.max(0, age) } : null;
}

async function playRound(state, length = ROUND_MS) {
  shown = state;
  score(state, length);
  if (stillness.matches) return;
  round = { start: performance.now(), length };
  await wait(length);
  round = null;
}

/** Corrects the crew's copy of the chart with what a ping or the porthole shows, and notes where the beast was. */
function learn(state) {
  const rocks = crew.rocks.map((row) => [...row]);
  const fallen = crew.fallen.map((row) => [...row]);
  const [x, y] = state.sub;
  const reveal = (cx, cy) => {
    if (state.grid[cy]?.[cx] !== "#" || rocks[cy][cx] === "#") return;
    rocks[cy][cx] = fallen[cy][cx] = "#";
  };
  Object.values(DELTAS).forEach(([dx, dy]) => reveal(x + dx, y + dy));
  if (state.pinged) {
    for (let dy = -PING_RADIUS; dy <= PING_RADIUS; dy++) {
      for (let dx = -PING_RADIUS; dx <= PING_RADIUS; dx++) reveal(x + dx, y + dy);
    }
  }
  const heard = state.pinged || state.ran === "silent";
  const last = crew.beast;
  crew = {
    rocks: rocks.map((row) => row.join("")),
    fallen: fallen.map((row) => row.join("")),
    beast: heard ? { at: state.beast, age: 0 } : last && { at: last.at, age: last.age + 1 },
  };
}

function cells() {
  let [x, y] = shown.sub;
  return course.map((name) => [(x += DELTAS[name][0]), (y += DELTAS[name][1])]);
}

/** What the planned orders would let the beast hear, as far as the crew's own chart can tell. */
function reach() {
  const ends = cells();
  const sounds = [];
  const stop = ends.at(-1);
  if (stop) sounds.push({ at: stop, loudness: LOUDNESS[gear], source: "engine" });
  for (const cell of ends) {
    if (shown.divers.some((diver) => same(diver, cell))) sounds.push({ at: cell, loudness: LOUDNESS.winch, source: "winch" });
  }
  if (shot) {
    const [dx, dy] = DELTAS[shot];
    let at = shown.sub;
    for (let i = 0; i < DECOY_RANGE && crew.rocks[at[1] + dy]?.[at[0] + dx] === "."; i++) at = [at[0] + dx, at[1] + dy];
    sounds.push({ at, loudness: LOUDNESS.decoy, source: "decoy" });
  }
  return sounds;
}

function say(station, text) {
  cards[station].querySelector(".says").textContent = text;
}

function speak(station) {
  Object.entries(cards).forEach(([name, card]) => card.classList.toggle("speaking", name === station));
}

function refresh() {
  const { state, screens, felt } = view;
  const over = state.status !== "playing";
  say("sonar", state.pinged ? screens.sonar.split("\n").at(-1) : screens.sonar);
  say("chart", state.decoys ? `${state.decoys} decoys left. Fire one this round?` : "No decoys left.");
  $("#decoys").textContent = state.decoys ? `Fire a decoy (${state.decoys})` : "No decoys left";
  say("engine", `${state.air} rounds of air, ${state.battery} battery. ${gear}: up to ${STEPS[gear]} steps.`);
  say("helm", `At (${state.sub.join(",")}). Course: ${course.join(", ") || "stay here"}.`);
  $("#ping").disabled = busy || over || state.pinged;
  document.querySelectorAll("[data-shot]").forEach((button) => {
    button.disabled = busy || over || !state.decoys;
    button.setAttribute("aria-pressed", String(button.dataset.shot === shot));
  });
  document.querySelectorAll("[data-gear]").forEach((button) => {
    button.disabled = busy || over || COST[button.dataset.gear] > state.battery;
    button.setAttribute("aria-pressed", String(button.dataset.gear === gear));
  });
  $("#go").disabled = busy || over;
  $("#go span").textContent = course.length ? "Go" : "Wait a round";
  document.querySelectorAll("[data-steer]").forEach((button) => {
    button.disabled = busy || over;
  });
  $("#clear").disabled = busy || over || !course.length;
  const first = "Pick up the three divers, then leave by the light on the right. The red mark is the beast, asleep: three rounds of cruising will not wake it.";
  const all = "Everybody is aboard. Now the way out, on the right.";
  const goal = over ? "" : history.length === 0 ? first : state.divers.length === 0 ? all : "";
  news.textContent = hint || [...felt, goal].join(" ").trim();
}

function plot(direction) {
  if (busy) return;
  hint = "";
  if (course.length >= STEPS[gear]) {
    hint = `That is all for this round: ${gear} allows ${STEPS[gear]} ${STEPS[gear] === 1 ? "step" : "steps"}.`;
    refresh();
    return;
  }
  const from = cells().at(-1) ?? shown.sub;
  course.push(direction);
  const to = cells().at(-1);
  if (crew.rocks[to[1]]?.[to[0]] !== ".") {
    course.pop();
    refused = { from, to, start: performance.now() };
    hint = `Rock. There is no way ${direction} from there.`;
  }
  refresh();
}

function choose(name) {
  if (busy || COST[name] > view.state.battery) return;
  hint = "";
  gear = name;
  course = course.slice(0, STEPS[gear]);
  refresh();
}

function aim(direction) {
  if (busy || !view.state.decoys) return;
  shot = shot === direction ? null : direction;
  refresh();
}

/** Runs one exchange with the server, and says so if it is gone. */
async function guarded(work) {
  if (busy) return;
  busy = true;
  hint = "";
  refused = null;
  refresh();
  try {
    await work();
  } catch (error) {
    news.textContent = `The game server did not answer (${error.message}). Is it still running?`;
    return;
  }
  busy = false;
  refresh();
}

const ping = () => guarded(async () => {
  view = await api("step", { name: "ping" });
  shown = view.state;
  sound("ping", { side: sideOf(shown.sub) });
  sound("breath", { delay: 0.9, side: sideOf(shown.beast) - sideOf(shown.sub) });
  learn(shown);
});

const go = () => guarded(async () => {
  const orders = [{ name: "listen" }, { name: shot ? `decoy_${shot}` : "hold" }, { name: gear }, { name: "steer", args: { course } }];
  for (const order of orders) view = await api("step", order);
  history.push(view.state);
  shot = null;
  course = [];
  await playRound(view.state);
  learn(view.state);
  if (COST[gear] > view.state.battery) gear = "silent";
  if (view.state.status !== "playing") finish();
});

function finish() {
  $("#intro").classList.add("over");
  $("#intro p").textContent = view.state.status === "won"
    ? "Everybody is out. Now see how close it was."
    : "The cave keeps you. See what was really down there.";
  $("#intro-watch").textContent = "Show the beast";
  $("#intro-watch").onclick = reveal;
  $("#intro-dive").textContent = "Dive again";
  const mine = run;
  setTimeout(() => {
    if (mine === run) $("#intro").hidden = false;
  }, 1600);
}

/** The dive that was just played, with nothing hidden. */
async function reveal() {
  const mine = ++run;
  $("#intro").hidden = true;
  crew = null;
  busy = true;
  for (const state of history) {
    await playRound(state);
    if (mine !== run) return;
  }
  $("#intro").hidden = false;
}

async function watch() {
  const mine = ++run;
  $("#intro").hidden = true;
  document.body.classList.add("watching");
  busy = true;
  crew = null;
  round = null;
  news.textContent = "A scripted crew. Each station sees only its own screen and has one message a round.";
  const { steps } = await api("demo");
  shown = steps[0].state;
  Object.keys(cards).forEach((station) => say(station, ""));
  for (const [i, step] of steps.entries()) {
    if (i === 0) continue;
    const station = steps[i - 1].state.station;
    if (step.name !== "steer") shown = step.state;
    if (steps[i - 1].name === "steer") Object.keys(cards).forEach((name) => say(name, ""));
    if (step.name === "ping") {
      news.textContent = "PING. Everything within 10 steps hears it.";
      sound("ping", { side: sideOf(shown.sub) });
      await wait(900);
    } else {
      speak(station);
      say(station, step.message);
      await wait(SPEAK_MS);
    }
    if (mine !== run) return;
    if (step.name !== "steer") continue;
    await wait(READ_MS);
    if (mine !== run) return;
    speak(null);
    news.textContent = step.felt.join(" ");
    await playRound(step.state);
    if (mine !== run) return;
  }
  await wait(1500);
  if (mine !== run) return;
  $("#intro").classList.add("over");
  $("#intro p").textContent = "Your turn. You get all four screens, and the beast stays in the dark.";
  $("#intro-watch").textContent = "Watch again";
  $("#intro-watch").onclick = watch;
  $("#intro-dive").textContent = "Take the submarine";
  $("#intro").hidden = false;
}

/** Hands the page to a dive with three mates. It has its own screens, and knows no more than they do. */
async function join() {
  run += 1;
  crew = null;
  round = null;
  busy = true;
  document.querySelector("main").hidden = true;
  const { board } = await import("./aboard.js");
  board(() => {
    document.querySelector("main").hidden = false;
    document.body.classList.remove("watching");
    $("#intro").hidden = false;
  });
}

async function dive() {
  run += 1;
  document.body.classList.remove("watching");
  $("#intro").hidden = true;
  speak(null);
  busy = false;
  await guarded(async () => {
    view = await api("reset", {});
    round = null;
    shown = view.state;
    [gear, shot, course, history] = ["cruise", null, [], []];
    crew = { rocks: shown.chart, fallen: shown.chart.map((row) => ".".repeat(row.length)), beast: null };
    learn(shown);
  });
}

function resize() {
  const width = canvas.parentElement.clientWidth;
  tile = Math.max(8, Math.round((width * Math.min(devicePixelRatio, 2)) / shown.grid[0].length));
  canvas.width = shown.grid[0].length * tile;
  canvas.height = shown.grid.length * tile;
}

let quiet = false;
function toggleMute() {
  quiet = !quiet;
  mute(quiet);
  for (const id of ["#mute", "#hush"]) $(id).setAttribute("aria-pressed", String(quiet));
}

function listen() {
  addEventListener("resize", resize);
  addEventListener("pointerdown", wake);
  addEventListener("keydown", wake);
  $("#mute").onclick = $("#hush").onclick = toggleMute;
  addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key.toLowerCase() === "m") toggleMute();
    if (!crew) return;
    if (event.key === "Enter" && event.target.matches("button")) return;
    const act = {
      Enter: go, Backspace: () => { course.pop(); hint = ""; refresh(); }, p: ping,
      ...Object.fromEntries(Object.entries(KEYS).map(([key, name]) => [key, () => plot(name)])),
      ...Object.fromEntries(Object.entries(GEARS).map(([key, name]) => [key, () => choose(name)])),
    }[event.key.length === 1 ? event.key.toLowerCase() : event.key];
    if (!act) return;
    event.preventDefault();
    if (!busy) act();
  });
  // After a mouse click, Enter should steer the submarine and not press the same button again.
  addEventListener("click", (event) => {
    if (event.detail > 0) event.target.closest("button")?.blur();
  });
  canvas.addEventListener("click", (event) => {
    if (!crew || busy) return;
    const box = canvas.getBoundingClientRect();
    const spot = [
      Math.floor(((event.clientX - box.left) / box.width) * shown.grid[0].length),
      Math.floor(((event.clientY - box.top) / box.height) * shown.grid.length),
    ];
    const [x, y] = cells().at(-1) ?? shown.sub;
    const step = Object.entries(DELTAS).find(([, [dx, dy]]) => same([x + dx, y + dy], spot));
    if (step) plot(step[0]);
  });
  $("#ping").onclick = ping;
  $("#go").onclick = go;
  $("#clear").onclick = () => { course = []; hint = ""; refresh(); };
  document.querySelectorAll("[data-steer]").forEach((b) => (b.onclick = () => plot(b.dataset.steer)));
  document.querySelectorAll("[data-shot]").forEach((b) => (b.onclick = () => aim(b.dataset.shot)));
  document.querySelectorAll("[data-gear]").forEach((b) => (b.onclick = () => choose(b.dataset.gear)));
  $("#watch").onclick = $("#intro-watch").onclick = watch;
  $("#dive").onclick = $("#intro-dive").onclick = dive;
  $("#intro-mates").onclick = join;
}

try {
  await loadSprites();
  view = await api("state");
  shown = view.state;
  resize();
  refresh();
  listen();
  requestAnimationFrame(draw);
  if (location.search === "?watch") watch();
  if (location.search === "?dive") dive();
  if (location.search === "?mates") join();
} catch (error) {
  news.textContent = `The game could not start: ${error.message}`;
}
