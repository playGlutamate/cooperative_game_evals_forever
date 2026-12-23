// The page of one person. The server decides what this person may know, and this page draws nothing else.
import { showEnding } from "./ending.js";
import { drawQr, LONGEST } from "./qr.js";
import { drawState } from "./render.js";
import { chartScale, drawChart, drawHelm, drawSonar } from "./screens.js";
import { mute, play as sound, wake } from "./sound.js";

const STATIONS = {
  sonar: ["Sonar", "Hears where the beast is. Can ping."],
  chart: ["Chart", "Has the map. Fires decoys."],
  engine: ["Engine", "Air and battery. Sets how fast, and how loud."],
  helm: ["Helm", "Knows where you are. Steers."],
};
const DIRECTIONS = { left: "◀", up: "▲", down: "▼", right: "▶" };
const KEYS = { ArrowLeft: "left", ArrowUp: "up", ArrowDown: "down", ArrowRight: "right" };
const ROUND_MS = 1900;
const READ_MS = 900;
const HOLD_MS = 3000; // how long the last moment stays before the replay
const RETRY_MS = 1500;
const PROBLEM_MS = 5000;
const KEEP = "hush-crew";

const $ = (selector) => document.querySelector(selector);
const cards = Object.fromEntries([...document.querySelectorAll("article")].map((a) => [a.dataset.station, a]));
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

let me = null; // { key, link }
let view = null;
let heardRound = 0;
let picked = null; // The cell that Chart points at.
let marks = new Set(); // Chart's own crosses. They stay on this phone.
let quiet = false;
let showing = 0; // Counts up to stop a replay that is no longer wanted.
let hushed = null; // The timer that takes a refusal away.
let frame = null; // What the last screen shows: { state, start, length }.

async function send(path, body = {}) {
  const response = await fetch(`api/${path}`, { method: "POST", body: JSON.stringify({ key: me?.key, ...body }) });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error), { status: response.status });
  return data;
}

function complain(text) {
  clearTimeout(hushed);
  $("#problem").textContent = text;
  hushed = setTimeout(() => ($("#problem").textContent = ""), PROBLEM_MS);
}

/** Sends an order and shows its result. What the server refuses is said, not hidden. */
async function act(path, body) {
  $("#problem").textContent = "";
  try {
    show(await send(path, body));
  } catch (error) {
    complain(error.status ? error.message : "The submarine does not answer. Is the server still running?");
  }
}

const element = (name, text, attributes = {}) => {
  const made = document.createElement(name);
  made.textContent = text;
  Object.entries(attributes).forEach(([key, value]) => made.setAttribute(key, value));
  return made;
};
const person = (number) => view.people.find((p) => p.number === number) ?? null;
/** An element and not a part of the name, so that nobody can put it on by calling themselves "AI Ann". */
const badge = () => element("i", "AI", { class: "ai", title: "This is a program" });
const called = ({ number, name, agent }) => [...(agent ? [badge(), " "] : []), number === view.you ? "you" : name];

function showLobby() {
  $("#seats").replaceChildren(...Object.entries(STATIONS).map(([station, [name, what]]) => {
    const holder = view.seats[station] === null ? null : person(view.seats[station]);
    const mine = holder?.number === view.you;
    const button = element("button", "", { type: "button", "data-station": station, "aria-pressed": String(mine) });
    const who = element("span", "");
    who.append(...(mine ? ["You"] : holder ? [...called(holder), holder.away ? " (away)" : ""] : ["Free"]));
    button.append(element("b", name), who, element("small", what));
    button.disabled = Boolean(holder) && !mine && !holder.away && !holder.agent;
    button.onclick = () => act("sit", { station });
    return button;
  }));
  $("#start").disabled = Object.values(view.seats).includes(null) || !view.mine.length;
}

function showCrew() {
  $("#crew").replaceChildren(...Object.entries(STATIONS).map(([station, [name]]) => {
    const holder = person(view.seats[station]);
    const ready = view.ready.includes(station);
    const box = element("div", "", { "data-station": station });
    box.append(element("span", `${name}: `));
    box.lastChild.append(...(holder ? called(holder) : ["nobody"]));
    const gone = !holder || holder.away;
    box.className = gone ? "is-away" : ready ? "is-ready" : "";
    box.title = ready ? "Ready" : "Not ready";
    if (gone && holder?.number !== view.you || holder?.agent) {
      box.append(element("button", "Take over", { type: "button" }));
      box.lastChild.onclick = () => act("sit", { station });
    }
    // Somebody without a station, such as a friend whose phone was locked for a while, can be given one of yours.
    const idle = view.people.find((p) => p.number !== view.you && !p.agent && !p.away && !Object.values(view.seats).includes(p.number));
    if (idle && holder?.number === view.you) {
      box.append(element("button", `Give to ${idle.name}`, { type: "button" }));
      box.lastChild.onclick = () => act("give", { station, to: idle.number });
    }
    return box;
  }));
}

const say = (station, text) => (cards[station].querySelector(".says").textContent = text);

function showStations() {
  for (const [station, card] of Object.entries(cards)) {
    card.hidden = !view.mine.includes(station);
    const ready = view.ready.includes(station);
    card.classList.toggle("is-ready", ready);
    const button = card.querySelector(".ready");
    button.textContent = ready ? "Ready. Tap to change" : "Ready";
    button.setAttribute("aria-pressed", String(ready));
    button.onclick = () => act("ready", { station, ready: !ready });
  }
  const { sonar, chart, engine, helm } = view.screens;
  if (sonar) {
    say("sonar", sonar.pinged ? "Echo: this is the real rock around you, and the beast." : sonar.text);
    $("#ping").disabled = sonar.pinged || view.ready.includes("sonar");
  }
  if (chart) {
    const where = picked ? `You point at (${picked.join(",")}). Tap it again to mark it.` : "Where are we? Ask Helm, then tap the chart there.";
    say("chart", where);
    $("#decoys").hidden = chart.vents.length > 0;
    const shots = Object.entries(DIRECTIONS).map(([name, arrow]) => {
      const button = element("button", arrow, { type: "button", "aria-label": `Decoy ${name}`, "aria-pressed": String(chart.decoy === name) });
      button.disabled = !chart.decoys;
      button.onclick = () => act("plan", { station: "chart", value: chart.decoy === name ? null : name });
      return button;
    });
    $("#decoys").replaceChildren(element("span", `Fire a decoy (${chart.decoys})`), ...shots);
  }
  if (engine) showEngine(engine);
  if (helm) showHelm(helm);
}

function showEngine(engine) {
  const gauge = (name, value, full, low) => {
    const row = element("div", "");
    const meter = element("meter", "", { min: 0, max: full, low, optimum: full, value });
    row.append(element("span", name), meter, element("b", value));
    return row;
  };
  $("#gauges").replaceChildren(gauge("Air", engine.air, 22, 6), gauge("Battery", engine.battery, 20, 5), gauge("Hull", engine.hull, 2, 2));
  const loud = engine.sounds.map(({ source, loudness }) => `${source} ${loudness}`).join(", ") || "nothing";
  say("engine", engine.sounds.length
    ? `Last round we made: ${loud}. The beast hears it that many steps away. How near is it? Ask Sonar.`
    : "How near is the beast? Ask Sonar. After a silent round, Sonar hears exactly where it is.");
  const roar = engine.roar === 0 ? "The vents roar THIS round, 16 loud: be noisy now!" : `The vents roar in ${engine.roar} ${engine.roar === 1 ? "round" : "rounds"}${engine.expected === null ? "" : `, not ${engine.expected}`}. Chart knows where.`;
  if (engine.roar !== null) cards.engine.querySelector(".says").prepend(element("b", `${roar} `));
  $("#gears").replaceChildren(...engine.gears.map(({ name, steps, loudness, battery }) => {
    const button = element("button", name, { type: "button", "aria-pressed": String(name === engine.gear) });
    button.append(element("small", `${steps} ${steps === 1 ? "step" : "steps"}`), element("small", `loud ${loudness}`), element("small", `battery ${battery}`));
    button.disabled = battery > engine.battery;
    button.onclick = () => act("plan", { station: "engine", value: name });
    return button;
  }));
}

function steer(course) {
  act("plan", { station: "helm", value: course });
}

function showHelm(helm) {
  say("helm", `${helm.bump ? `${helm.bump} Tell Chart. ` : ""}You are at (${helm.at.join(",")}). `
    + `${helm.gear}: ${helm.steps} ${helm.steps === 1 ? "step" : "steps"}. Course: ${helm.course.join(", ") || "stay here"}.`);
  const arrows = Object.entries(DIRECTIONS).map(([name, arrow]) => {
    const button = element("button", arrow, { type: "button", "aria-label": `Steer ${name}` });
    button.disabled = helm.course.length >= helm.steps;
    button.onclick = () => steer([...helm.course, name]);
    return button;
  });
  const undo = element("button", "Undo", { type: "button" });
  undo.disabled = !helm.course.length;
  undo.onclick = () => steer(helm.course.slice(0, -1));
  $("#course").replaceChildren(...arrows, undo);
}

/** The round as this station hears it. In one room, four phones together make the whole sound. */
function listen() {
  if (view.round === heardRound || view.phase !== "dive") return;
  const first = heardRound === 0 || view.round === 1;
  heardRound = view.round;
  if (first) return;
  const { sonar, engine } = view.screens;
  if (engine) {
    for (const { source } of engine.sounds) {
      if (source === "engine") sound("engine", { steps: 3 });
      if (source === "decoy") sound("decoy");
    }
  }
  if (view.events.includes("roar")) sound("vent");
  if (view.events.includes("bump")) sound("bump", { delay: 0.6 });
  if (view.events.includes("rescue")) sound("winch", { delay: 0.5 });
  if (view.events.includes("wakes")) sound("wakes", { delay: 1.1 });
  if (view.events.includes("bite")) {
    sound("bite", { delay: 1.4 });
    navigator.vibrate?.([0, 1400, 300, 80, 200]);
  }
  if (sonar?.beast) sound("breath", { delay: 1.8, side: sonar.beast[0] / 12 });
}

function showChat() {
  const lines = view.chat.map(({ name, text, agent }) => {
    const line = element("li", "");
    if (agent) line.append(badge(), " ");
    line.append(element("b", `${name}: `), text);
    return line;
  });
  $("#agents").hidden = !view.people.some((p) => p.agent);
  $("#chat").replaceChildren(...lines);
  $("#chat").scrollTop = $("#chat").scrollHeight;
}

function show(next) {
  // Two answers can cross on the way. The older one must not win.
  if (view && next.version < view.version) return;
  const before = view?.phase;
  view = next;
  for (const [name, id] of [["lobby", "#lobby"], ["dive", "#dive"], ["over", "#over"]]) $(id).hidden = view.phase !== name;
  $("#join").hidden = true;
  $("#talk").hidden = false;
  showChat();
  $("#round").textContent = view.phase === "dive"
    ? `${view.cave.title} · ${view.round} of 22 · Divers ${view.rescued}/${view.divers}` : "";
  if (view.phase === "lobby") showLobby();
  if (view.phase === "dive") {
    if (before !== "dive") {
      showing += 1;
      heardRound = 0;
      picked = null;
      marks = new Set();
      scrollTo(0, 0);
    }
    tell();
    showCrew();
    showStations();
    listen();
  }
  if (view.phase === "over" && before !== "over") reveal({ hold: true });
}

/** What everybody aboard notices. It flashes in every round, so that the same news twice is seen twice. */
function tell() {
  const goal = `${view.cave.title}: ${view.cave.about} Fetch the three divers, then reach the way out, before the air is gone. Only you see your screen: say what is on it.`;
  const next = view.rescued === view.divers ? "All divers are aboard. Now the way out!" : "";
  const taker = person(view.lost_to)?.name;
  if (!view.mine.length) {
    $("#news").textContent = taker
      ? `${taker} took over while you were away. Ask for a station back: they can give you one.`
      : "All four stations are taken. Somebody can give you one.";
    return;
  }
  $("#news").textContent = view.round === 1 ? goal : [...view.felt, next].join(" ").trim() || "A quiet round.";
  if ($("#news").dataset.round === String(view.round)) return;
  $("#news").dataset.round = view.round;
  $("#news").classList.remove("fresh");
  void $("#news").offsetWidth; // starts the animation again
  $("#news").classList.add("fresh");
}

/** Everybody watches the whole truth, with what was said on the way. */
async function reveal({ hold = false } = {}) {
  const mine = ++showing;
  showEnding($(".ending"), view, (station) => {
    const holder = person(view.seats[station]);
    if (!holder) return "nobody";
    return `${holder.number === view.you ? "You" : holder.name}${holder.agent ? " (AI)" : ""}`;
  });
  $("#again").disabled = !view.mine.length;
  let story;
  try {
    ({ story } = await send("story"));
  } catch {
    complain("The replay could not be loaded.");
    return;
  }
  if (hold) {
    $("#said").textContent = "";
    frame = { state: story.at(-1).state, start: 0, length: 1 };
    await wait(HOLD_MS);
  }
  for (const [index, { state, said }] of story.entries()) {
    if (mine !== showing) return;
    const last = said.slice(-3).map(({ name, text }) => `${name}: ${text}`).join("\n");
    $("#said").textContent = last;
    if (index > 0) {
      frame = { state: story[index - 1].state, start: 0, length: 1 };
      await wait(last ? READ_MS : 150);
      if (mine !== showing) return;
      hear(state);
    }
    frame = { state, start: performance.now(), length: index && !stillness.matches ? ROUND_MS : 1 };
    await wait(index ? ROUND_MS : READ_MS);
  }
}

function hear(state) {
  const near = Math.abs(state.beast[0] - state.sub[0]) + Math.abs(state.beast[1] - state.sub[1]);
  for (const { source } of state.sounds) sound(source, { delay: source === "engine" ? 0 : 0.5 });
  if (state.events.includes("wakes")) sound("wakes", { delay: 1.1 });
  if (state.events.includes("bite")) sound("bite", { delay: 1.7 });
  if (state.mood === "hunting") for (const delay of [0.2, 0.9, 1.6]) sound("heart", { delay, loud: Math.max(0.15, 1 - near / 16) });
  if (state.status === "won") sound("escape", { delay: 1.5 });
  if (state.status === "lost") sound("lost", { delay: 1.8 });
}

/** Sizes a canvas to its place on the page, in real pixels. */
function fit(canvas, ratio) {
  const width = Math.max(1, Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 2)));
  const height = Math.round(width * ratio);
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
  return width;
}

function draw(now) {
  const clock = stillness.matches ? 0 : now / 1000;
  if (view?.phase === "dive") {
    for (const [station, screen] of Object.entries(view.screens)) {
      const canvas = cards[station].querySelector("canvas");
      if (!canvas) continue;
      const ratio = station === "chart" ? chartScale(1).height : 1;
      const width = fit(canvas, ratio);
      const ctx = canvas.getContext("2d");
      if (station === "sonar") drawSonar(ctx, width, screen, clock);
      if (station === "chart") drawChart(ctx, width, screen, picked, marks);
      if (station === "helm") drawHelm(ctx, width, screen, clock);
    }
  } else if (view?.phase === "over" && frame) {
    const { grid } = frame.state;
    const canvas = $("#cave");
    const tile = Math.max(8, Math.round((canvas.parentElement.clientWidth * Math.min(devicePixelRatio, 2)) / grid[0].length));
    const [width, height] = [grid[0].length * tile, grid.length * tile];
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    const t = Math.min(1, (now - frame.start) / frame.length);
    drawState(canvas.getContext("2d"), frame.state, {}, { tile, clock, t });
  }
  requestAnimationFrame(draw);
}

/** Asks for news again and again. The server answers when there is some. */
async function follow() {
  for (;;) {
    try {
      show(await send("view", { version: view?.version ?? null }));
      if ($("#problem").dataset.lost) {
        $("#problem").textContent = "";
        delete $("#problem").dataset.lost;
      }
    } catch (error) {
      clearTimeout(hushed);
      if (error.status === 403) {
        sessionStorage.removeItem(KEEP);
        me = null;
        askToJoin(error.message);
        return;
      }
      $("#problem").textContent = "The connection is lost. Trying again…";
      $("#problem").dataset.lost = "yes";
      await wait(RETRY_MS);
    }
  }
}

function askToJoin(problem = "") {
  view = null;
  for (const id of ["#lobby", "#dive", "#over", "#talk"]) $(id).hidden = true;
  $("#join").hidden = false;
  $("#problem").textContent = problem;
  const code = new URLSearchParams(location.search).get("code");
  if (code) $("#code").value = code;
  $("#code-row").hidden = Boolean(code) && !problem;
  $("#name").focus();
}

function aboard() {
  $("#link").textContent = me.link;
  const here = ["127.0.0.1", "localhost"].includes(new URL(me.link).hostname);
  $("#qr").hidden = here || me.link.length > LONGEST;
  $("#invite").classList.toggle("no-code", $("#qr").hidden);
  if (here) $("#how").textContent = "One window for each person. Open this link in the others:";
  if (!$("#qr").hidden) drawQr($("#qr"), me.link);
  follow();
}

$("#join").onsubmit = async (event) => {
  event.preventDefault();
  wake();
  try {
    me = await send("join", { name: $("#name").value, code: $("#code").value });
    sessionStorage.setItem(KEEP, JSON.stringify(me));
    $("#problem").textContent = "";
    aboard();
  } catch (error) {
    $("#problem").textContent = error.status ? error.message : "The submarine does not answer.";
    if (error.status === 403) $("#code-row").hidden = false;
  }
};
$("#say").onsubmit = (event) => {
  event.preventDefault();
  if ($("#text").value.trim()) act("say", { text: $("#text").value });
  $("#text").value = "";
};
$("#start").onclick = () => act("start", { cave: $("#which-cave").value });
$("#again").onclick = () => act("start");
$("#replay").onclick = () => reveal();
$("#ping").onclick = () => {
  sound("ping");
  act("ping");
};
$("#mute").onclick = () => {
  quiet = !quiet;
  mute(quiet);
  $("#mute").setAttribute("aria-pressed", String(quiet));
  $("#mute").textContent = quiet ? "Unmute" : "Mute";
};
cards.chart.querySelector("canvas").onclick = (event) => {
  const box = event.target.getBoundingClientRect();
  const { cell, edge } = chartScale(box.width);
  const spot = [event.clientX - box.left, event.clientY - box.top].map((v) => Math.floor((v - edge) / cell));
  const { chart } = view.screens.chart;
  if (chart[spot[1]]?.[spot[0]] === undefined) return;
  const key = spot.join(",");
  if (picked?.join(",") === key && !marks.delete(key)) marks.add(key);
  picked = spot;
  showStations();
};
addEventListener("pointerdown", wake);
addEventListener("keydown", (event) => {
  const helm = view?.phase === "dive" && view.screens.helm;
  if (!helm || event.target.matches("input") || event.ctrlKey || event.metaKey || event.altKey) return;
  if (KEYS[event.key] && helm.course.length < helm.steps) steer([...helm.course, KEYS[event.key]]);
  else if (event.key === "Backspace") steer(helm.course.slice(0, -1));
  else return;
  event.preventDefault();
});

me = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
requestAnimationFrame(draw);
if (me) aboard();
else askToJoin();
