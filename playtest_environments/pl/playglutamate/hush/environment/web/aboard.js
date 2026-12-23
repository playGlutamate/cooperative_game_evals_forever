// One person at one station, with three scripted mates at the others. The server decides who knows what: it sends
// this player's screen and what the crew said, and the cave itself only when the dive is over.
import { showEnding } from "./ending.js";
import { drawState } from "./render.js";
import { chartScale, drawChart, drawHelm, drawSonar } from "./screens.js";
import { play as sound } from "./sound.js";

const NAMES = { helm: "Helm", sonar: "Sonar", chart: "Chart", engine: "Engine" };
const ARROWS = { left: "◀", up: "▲", down: "▼", right: "▶" };
const KEYS = { ArrowLeft: "left", ArrowUp: "up", ArrowDown: "down", ArrowRight: "right" };
const DELTAS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const GEARS = { silent: [1, 2, 0], cruise: [3, 6, 1], sprint: [5, 10, 3] }; // steps, loudness, battery
const DARK_MS = 1500; // the round itself, which nobody sees
const LINE_MS = 380;
const REPLAY_MS = 2400;
const HOLD_MS = 3000;

const $ = (selector) => document.querySelector(`#aboard ${selector}`);
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

let leave = () => {};
let post = "helm";
let cave = "the_cave";
let view = null;
let course = [];
let busy = false;
let heard = 0; // the last line that is on the page
let lines = {}; // the latest line of each station
let called = []; // the way that Chart called last
let awake = false; // the beast, as far as everybody aboard has felt
let playing = 0; // counts up to stop a replay
let frame = null; // { state, start, length } of the replay

const element = (name, text = "", attributes = {}) => {
  const made = document.createElement(name);
  made.textContent = text;
  Object.entries(attributes).forEach(([key, value]) => made.setAttribute(key, value));
  return made;
};
function button(text, act, { pressed, disabled = false, label, key } = {}) {
  const made = element("button", text, { type: "button" });
  if (pressed !== undefined) made.setAttribute("aria-pressed", String(pressed));
  if (label) made.setAttribute("aria-label", label);
  if (key) made.append(" ", element("kbd", key));
  made.disabled = disabled;
  made.onclick = act;
  return made;
}

async function send(what, value = null) {
  const response = await fetch(`api/mates/${what}`, { method: "POST", body: JSON.stringify({ value }) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

/** One order at a time. What cannot be done is said. */
async function order(what, value) {
  if (busy) return null;
  busy = true;
  $("#trouble").textContent = "";
  show();
  try {
    return await send(what, value);
  } catch (error) {
    $("#trouble").textContent = error.message;
    return null;
  } finally {
    busy = false;
  }
}

async function ask(what, value) {
  const next = await order(what, value);
  if (!next) return show();
  view = next;
  course = course.slice(0, steps());
  if (what === "ping") {
    sound("ping");
    sound("breath", { delay: 0.9 });
  }
  show();
  await speak();
}

const capital = (text) => text.replace(/^./, (c) => c.toUpperCase());
const steps = () => GEARS[view.orders.gear][0];
const own = () => view.screens[post];

/** The cells of the player's plan, from where Helm says that we are. */
function cells() {
  let [x, y] = post === "helm" ? own().at : view.notes.at;
  return course.map((name) => [(x += DELTAS[name][0]), (y += DELTAS[name][1])]);
}

function plot(name) {
  if (busy || !["helm", "chart"].includes(post)) return;
  $("#trouble").textContent = "";
  if (course.length >= steps()) {
    const most = steps();
    $("#trouble").textContent = `That is all for this round: ${view.orders.gear} allows ${most} ${most === 1 ? "step" : "steps"}.`;
    return;
  }
  course.push(name);
  const [x, y] = cells().at(-1);
  const rock = post === "helm"
    ? course.length === 1 && own().rock.includes(name)
    : own().chart[y]?.[x] !== "." || view.notes.collapsed.some(([i, j]) => i === x && j === y);
  if (rock) {
    course.pop();
    $("#trouble").textContent = `Rock. There is no way ${name} from there.`;
  }
  show();
}

function undo() {
  if (busy) return;
  course.pop();
  show();
}

async function go() {
  if (busy) return;
  const before = view;
  const plan = ["helm", "chart"].includes(post) ? course : null;
  const next = await order("go", plan);
  if (!next) return show();
  course = [];
  busy = true;
  show();
  $("#bridge").classList.add("running");
  $("#felt").textContent = "…";
  hear(before.orders, plan, next);
  await wait(stillness.matches ? 300 : DARK_MS);
  $("#bridge").classList.remove("running");
  busy = false;
  view = next;
  if (view.phase === "over") return end();
  lines = {};
  show();
  tell();
  await speak();
}

/** The round as everybody aboard hears it: nothing here says where the beast is. */
function hear(orders, plan, next) {
  if (plan === null || plan.length) sound("engine", { steps: 3 });
  if (orders.decoy) sound("decoy", { delay: 0.1 });
  const events = next.events ?? [];
  if (events.includes("roar")) sound("vent", { delay: 0.1 });
  if (events.includes("bump")) sound("bump", { delay: 0.5 });
  if (events.includes("rescue")) sound("winch", { delay: 0.4 });
  if (events.includes("wakes")) sound("wakes", { delay: 0.9 });
  if (events.includes("bite") || next.outcome === "sunk") sound("bite", { delay: 1.2 });
  if (next.outcome) sound(next.outcome === "won" ? "escape" : "lost", { delay: 1.4 });
  if (post === "sonar" && next.screens?.sonar.beast) sound("breath", { delay: 1.6, side: next.screens.sonar.beast[0] / 12 });
}

function tell() {
  const { round, felt, events, rescued, divers } = view;
  const goal = "Fetch the three divers, then reach the way out. Your mates tell you what they see.";
  const all = rescued === divers ? "All divers are aboard. Now the way out!" : "";
  $("#felt").textContent = round === 1 ? goal : [...felt, all].join(" ").trim() || "No contact.";
  // Everybody aboard feels it wake and settle down, so this gives nothing away.
  if (events.includes("wakes")) awake = true;
  if (events.includes("sleeps")) awake = false;
  $("#bridge").classList.toggle("awake", awake);
  if (awake) for (const delay of [0.1, 0.7]) sound("heart", { delay, loud: 0.35 });
  if (events.includes("bite") && !stillness.matches) {
    $("#bridge").classList.add("bitten");
    navigator.vibrate?.([300, 80, 200]);
    setTimeout(() => $("#bridge").classList.remove("bitten"), 900);
  }
}

/** New lines come one after the other, so that they can be read as they are said. Nobody has to wait for them. */
async function speak() {
  const mine = ++playing;
  const seats = Object.fromEntries(Object.entries(view.seats).map(([station, number]) => [number, station]));
  for (const { line, number, text } of view.chat.filter((c) => c.line > heard)) {
    if (mine !== playing) return;
    heard = line;
    const station = seats[number];
    lines[station] = text;
    const way = station === "chart" && /Helm: ([a-z, ]+)/.exec(text);
    if (way) called = way[1].split(", ");
    // Only the words change: a button that is replaced while somebody presses it would not hear them.
    $("#hint").textContent = hint();
    document.querySelectorAll("#mates article").forEach((box) => {
      box.classList.toggle("speaking", box.dataset.station === station);
      if (box.dataset.station === "engine") box.classList.toggle("urgent", /\bNOW\b/.test(lines.engine));
      if (box.dataset.station === station) box.querySelector("p").textContent = text;
    });
    if (station !== post) await wait(stillness.matches ? 0 : LINE_MS);
  }
  document.querySelectorAll("#mates .speaking").forEach((box) => box.classList.remove("speaking"));
}

function show() {
  if (view?.phase !== "dive") return;
  const held = document.activeElement?.matches("#bridge button:focus-visible") ? document.activeElement.dataset.key : null;
  $("#post").dataset.station = post;
  $("#post h2").textContent = `You: ${NAMES[post]}`;
  $("#status").textContent = `${view.cave.title} · Round ${view.round} of 22 · Divers ${view.rescued} of ${view.divers}`;
  $("#mates").replaceChildren(...Object.keys(NAMES).filter((s) => s !== post).map(mate));
  $("#post canvas").hidden = post === "engine";
  $("#gauges").hidden = post !== "engine";
  if (post === "engine") gauges();
  $("#own").replaceChildren(...controls(post));
  $("#hint").textContent = hint();
  const still = (["helm", "chart"].includes(post) && !course.length) || view.orders.stay;
  $("#run").textContent = still ? "Wait a round" : "Go";
  $("#run").append(" ", element("kbd", "Enter"));
  // Every button is new, so whoever moves by keyboard gets their place back.
  document.querySelectorAll("#bridge button").forEach((b) => {
    b.dataset.key ||= `${b.closest("article")?.dataset.station ?? "own"} ${b.id || b.getAttribute("aria-label") || b.textContent}`;
    if (held && b.dataset.key === held) b.focus();
  });
}

function mate(station) {
  const box = element("article", "", { "data-station": station });
  const row = element("div", "", { class: "row", role: "group", "aria-label": `Ask ${NAMES[station]}` });
  row.append(...controls(station));
  box.append(element("h3", NAMES[station]), element("p", lines[station] ?? "…"), row);
  return box;
}

/** The same buttons, whether they are the player's own or ask a mate. */
function controls(station) {
  const { orders } = view;
  if (station === "sonar") return [button("Ping", () => ask("ping"), { disabled: orders.pinged, key: "P" })];
  if (station === "chart" && orders.decoys === null) return post === "chart" ? arrows() : [];
  if (station === "chart") {
    const shots = Object.entries(ARROWS).map(([name, arrow]) => button(arrow, () => ask("decoy", orders.decoy === name ? null : name), {
      pressed: orders.decoy === name, disabled: !orders.decoys, label: `Decoy ${name}`,
    }));
    const way = post === "chart" ? [element("span", "Way"), ...arrows(), element("i")] : [];
    return [...way, element("span", `Decoy (${orders.decoys})`), ...shots];
  }
  if (station === "engine") {
    return Object.keys(GEARS).map((name, i) => button(capital(name), () => ask("gear", name), {
      pressed: orders.gear === name, disabled: !orders.gears.includes(name), key: i + 1,
    }));
  }
  if (post === "helm") return arrows();
  return post === "chart" ? [] : [button("Stay here", () => ask("stay", !orders.stay), { pressed: orders.stay })];
}

function arrows() {
  const made = Object.entries(ARROWS).map(([name, arrow]) => button(arrow, () => plot(name), { label: `Steer ${name}` }));
  return [...made, button("Undo", undo, { disabled: !course.length })];
}

function hint() {
  const plan = course.map((name) => ARROWS[name]).join(" ") || "stay here";
  if (post === "helm") {
    const way = called.length ? `Chart calls ${called.map((name) => ARROWS[name]).join(" ")}. ` : "";
    return `${way}Your course: ${plan}.`;
  }
  if (post === "chart") return `The way you call to Helm: ${plan}.`;
  if (post === "sonar") return own().pinged ? "Echo: the real rock around us, and the beast." : capital(own().text.replace("Hydrophone, ", ""));
  const { roar, expected } = own();
  const vents = roar === null ? "" : roar === 0 ? "The vents roar NOW! "
    : `The vents roar in ${roar} ${roar === 1 ? "round" : "rounds"}${expected === null ? "" : `, not ${expected}`}. `;
  const [far, loud, cost] = GEARS[view.orders.gear];
  return vents + capital(`${view.orders.gear}: up to ${far} ${far === 1 ? "step" : "steps"}, heard ${loud} away, battery ${cost}.`);
}

function gauges() {
  const { air, battery, hull } = own();
  $("#gauges").replaceChildren(...[["Air", air, 22, 6], ["Battery", battery, 20, 5], ["Hull", hull, 2, 2]].map(([name, value, max, low]) => {
    const row = element("div");
    row.append(element("span", name), element("meter", "", { min: 0, max, low, optimum: max, value }), element("b", value));
    return row;
  }));
}

async function start(station) {
  post = station;
  playing += 1;
  $("#trouble").textContent = "The crew comes aboard…";
  $("#pick").inert = true;
  try {
    view = await send("start", { station, cave });
  } catch (error) {
    $("#trouble").textContent = `The dive could not start: ${error.message}`;
    return;
  } finally {
    $("#pick").inert = false;
  }
  $("#trouble").textContent = "";
  [course, lines, called, heard, awake] = [[], {}, [], 0, false];
  turn("bridge");
  show();
  tell();
  await speak();
}

function turn(part) {
  for (const name of ["pick", "bridge", "after"]) $(`#${name}`).hidden = name !== part;
  scrollTo(0, 0);
}

async function end() {
  turn("after");
  showEnding($(".ending"), view, (station) => (station === post ? "You" : "scripted mate"));
  await replay({ hold: true });
}

/** The whole truth, with what Sonar heard and what the player asked for. */
async function replay({ hold = false } = {}) {
  const mine = ++playing;
  const { story } = await send("story");
  if (hold) {
    // The last moment first, for a while.
    $("#said").replaceChildren();
    frame = { state: story.at(-1).state, start: 0, length: 1 };
    await wait(HOLD_MS);
  }
  for (const [i, { state, said }] of story.entries()) {
    if (mine !== playing) return;
    const told = said.filter(({ name, text }) => name === "Sonar" || (name === "Engine" && text.includes("roar NOW")) || (name === NAMES[post] && text.endsWith("!")));
    $("#said").replaceChildren(...told.map(({ name, text }) => {
      const line = element("p");
      line.append(element("b", name === NAMES[post] ? "You: " : `${name}: `), text);
      return line;
    }));
    if (i) {
      sound("engine", { steps: Math.max(1, state.sub_path.length - 1) });
      if (state.sounds.some(({ source }) => source === "vent")) sound("vent");
      if (state.events.includes("rescue")) sound("winch", { delay: 0.5 });
      if (state.events.includes("bite")) sound("bite", { delay: REPLAY_MS / 1000 - 0.4 });
    }
    frame = { state, start: performance.now(), length: i && !stillness.matches ? REPLAY_MS * 0.8 : 1 };
    await wait(i ? REPLAY_MS : 600);
  }
}

function fit(canvas, width, height) {
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
}

function draw(now) {
  const clock = stillness.matches ? 0 : now / 1000;
  const sharp = Math.min(devicePixelRatio, 2);
  if (view && !$("#bridge").hidden && view.phase === "dive" && post !== "engine") {
    const canvas = $("#post canvas");
    const width = Math.max(32, Math.round(canvas.clientWidth * sharp)); // it has none while it is hidden
    fit(canvas, width, Math.round(post === "chart" ? chartScale(width).height : width));
    const ctx = canvas.getContext("2d");
    if (post === "sonar") drawSonar(ctx, width, own(), clock);
    if (post === "helm") drawHelm(ctx, width, { ...own(), course }, clock);
    if (post === "chart") drawChart(ctx, width, own(), null, new Set(), { ...view.notes, way: cells() });
  }
  if (!$("#after").hidden && frame) {
    const canvas = $("#after canvas");
    const { grid } = frame.state;
    const tile = Math.max(8, Math.round((canvas.parentElement.clientWidth * sharp) / grid[0].length));
    fit(canvas, grid[0].length * tile, grid.length * tile);
    drawState(canvas.getContext("2d"), frame.state, {}, { tile, clock, t: Math.min(1, (now - frame.start) / frame.length) });
  }
  if (!document.querySelector("#aboard").hidden) requestAnimationFrame(draw);
}

function press(event) {
  if ($("#bridge").hidden || document.querySelector("#aboard").hidden || busy) return;
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "Enter" && event.target.matches("button")) return;
  const gear = Object.keys(GEARS)[Number(event.key) - 1];
  if (KEYS[event.key]) plot(KEYS[event.key]);
  else if (event.key === "Backspace") undo();
  else if (event.key === "Enter") go();
  else if (event.key.toLowerCase() === "p" && !view.orders.pinged) ask("ping");
  else if (gear && view.orders.gears.includes(gear)) ask("gear", gear);
  else return;
  event.preventDefault();
}

function tap(event) {
  if (post !== "chart" || busy) return;
  const box = event.target.getBoundingClientRect();
  const { cell, edge } = chartScale(box.width);
  const spot = [event.clientX - box.left, event.clientY - box.top].map((v) => Math.floor((v - edge) / cell));
  const [x, y] = cells().at(-1) ?? view.notes.at;
  const name = Object.keys(DELTAS).find((d) => x + DELTAS[d][0] === spot[0] && y + DELTAS[d][1] === spot[1]);
  if (name) plot(name);
}

let ready = false;
export function board(back) {
  leave = back;
  document.querySelector("#aboard").hidden = false;
  turn("pick");
  requestAnimationFrame(draw);
  if (ready) return;
  ready = true;
  document.querySelectorAll("#posts button").forEach((b) => (b.onclick = () => start(b.dataset.station)));
  document.querySelectorAll("#aboard .back").forEach((b) => (b.onclick = () => {
    playing += 1;
    document.querySelector("#aboard").hidden = true;
    leave();
  }));
  document.querySelectorAll("#caves button").forEach((b, _, all) => (b.onclick = () => {
    cave = b.dataset.cave;
    all.forEach((other) => other.setAttribute("aria-pressed", String(other === b)));
  }));
  $("#run").onclick = go;
  $("#once-more").onclick = () => start(post);
  $("#replay").onclick = () => replay();
  $("#other").onclick = () => { playing += 1; turn("pick"); };
  $("#post canvas").onclick = tap;
  addEventListener("keydown", press);
}
