// The server sends the island as flat shapes, back to front. This page draws them, makes the sea sway and sends orders.
const $ = (id) => document.getElementById(id);
const canvas = $("island");
const ctx = canvas.getContext("2d");
const WORLD = { width: 1200, height: 760, middle: [600, 385], island: [1010, 560] };
const SIZE = 58, SQUASH = 0.6;
const FRAME_MS = 62;
const JOBS = {
  fell: ["Fell the wood", (y) => `+${y.fell} timber`],
  quarry: ["Quarry", () => "+3 stone, 1 lower"],
  field: ["Field", (y) => `1 timber, ${y.field} food if tended`],
  house: ["House", (y) => `4 timber, ${y.house} beds`],
  dyke: ["Raise a dyke", (y) => `${y.dyke} higher, never built on`],
  tower: ["Lighthouse stage", () => "1 timber, 2 stone"],
};
// Each job keeps its number on every tile.
const KEYS = Object.keys(JOBS);
const ARROWS = {
  "east": "←", "north-east": "↙", "north-west": "↘", "west": "→", "south-west": "↗", "south-east": "↖",
};
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

let view = null;
let scene = null;
let busy = false;
let skip = false;
let hover = null;
let chosen = null;
let peek = null;
let fit = { scale: 1, x: 0, y: 0 };

async function send(path, body) {
  const reply = await fetch(path, body && { method: "POST", body: JSON.stringify(body) });
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

function resize() {
  const ratio = devicePixelRatio || 1;
  canvas.width = innerWidth * ratio;
  canvas.height = innerHeight * ratio;
  const panel = document.querySelector("footer").getBoundingClientRect();
  // The panel lies below the island, or beside it on a phone held sideways.
  const beside = panel.top < 60;
  $("news").style.bottom = beside ? "" : `${innerHeight - panel.top + 10}px`;
  const small = innerWidth <= 860;
  const top = beside ? 44 : small ? document.querySelector("header").getBoundingClientRect().bottom + 4 : 30;
  const wide = beside ? panel.left : small ? innerWidth : innerWidth - 60;
  const room = (beside ? innerHeight : panel.top) - top - 8;
  const scale = Math.min(wide / WORLD.island[0], room / WORLD.island[1]);
  const middle = beside ? wide / 2 : innerWidth / 2;
  fit = { scale, ratio, x: middle - WORLD.middle[0] * scale, y: top + room / 2 - WORLD.middle[1] * scale };
}

function sway(x, y, time) {
  return calm ? 0 : Math.sin(x * 0.021 + time * 0.0011) * 1.1 + Math.sin(y * 0.034 - time * 0.0008 + x * 0.008) * 1.1;
}

function trace(points, moving, time) {
  ctx.beginPath();
  for (let i = 0; i < points.length; i += 2) {
    const y = points[i + 1] + (moving ? sway(points[i], points[i + 1], time) : 0);
    i ? ctx.lineTo(points[i], y) : ctx.moveTo(points[i], y);
  }
  ctx.closePath();
}

function hexagon(name, scale = 1) {
  const [x, y] = scene.tops[name];
  const points = [];
  for (let i = 0; i < 6; i++) {
    const turn = (Math.PI / 3) * i;
    points.push(x + SIZE * scale * Math.sin(turn), y - SIZE * scale * SQUASH * Math.cos(turn));
  }
  return points;
}

function mark(name, fill, line) {
  trace(hexagon(name, 0.97));
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (line) { ctx.strokeStyle = line; ctx.lineWidth = 2.5; ctx.stroke(); }
}

function draw(time) {
  requestAnimationFrame(draw);
  if (!scene) return;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = 1;
  ctx.fillStyle = scene.shapes[0][1];
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const s = fit.scale * fit.ratio;
  ctx.setTransform(s, 0, 0, s, fit.x * fit.ratio, fit.y * fit.ratio);
  for (const [kind, colour, alpha, points] of scene.shapes) {
    ctx.globalAlpha = alpha;
    ctx.fillStyle = colour;
    if (kind === "flag" && !calm) {
      const wave = [...points];
      wave[3] += Math.sin(time * 0.006) * 3;
      trace(wave);
    } else trace(points, kind === "sea", time);
    ctx.fill();
  }
  ctx.globalCompositeOperation = "screen";
  ctx.globalAlpha = 1;
  for (const [x, y, radius, [r, g, b], strength] of scene.glows) {
    const light = ctx.createRadialGradient(x, y, 0, x, y, radius);
    const flicker = calm ? 1 : 0.95 + 0.05 * Math.sin(time * 0.007 + x);
    for (const [stop, share] of [[0, 1], [0.25, 0.5], [0.55, 0.16], [1, 0]]) {
      light.addColorStop(stop, `rgba(${r},${g},${b},${strength * share * flicker})`);
    }
    ctx.fillStyle = light;
    ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
  }
  ctx.globalCompositeOperation = "source-over";
  if (busy) return;
  const danger = view.next.match(/ at ([A-I]\d)/);
  const meant = holes().length ? holes() : danger ? [danger[1]] : [];
  if (!chosen && peek === null) for (const name of meant) mark(name, null, "#ff8a66");
  if (peek !== null) for (const name of view.covered[peek]) mark(name, "rgba(20,84,150,.55)", "rgba(190,226,255,.8)");
  if (hover && hover !== chosen) mark(hover, "rgba(255,255,255,.16)", "rgba(255,255,255,.75)");
  if (chosen) mark(chosen, "rgba(232,194,92,.22)", "#ffe29a");
}

// The hint names what is in danger, and then, if it can, the tiles where the water comes in.
const holes = () => view.next.split(" comes in at ")[1]?.match(/[A-I]\d/g) ?? [];

function tileAt(clientX, clientY) {
  const x = (clientX - fit.x) / fit.scale, y = (clientY - fit.y) / fit.scale;
  // Tiles further south are in front, so ask them first. A tall dyke may hide a hole, but not its outline.
  const outlined = chosen ? [] : holes();
  for (const name of [...outlined, ...Object.keys(scene.tops).reverse()]) {
    const [cx, cy] = scene.tops[name];
    const dx = Math.abs(x - cx) / SIZE, dy = Math.abs(y - cy) / (SIZE * SQUASH);
    if (dx <= Math.sqrt(3) / 2 && dy <= 1 - dx / Math.sqrt(3)) return name;
  }
  return null;
}

function make(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function showMenu() {
  const menu = $("menu");
  menu.hidden = !chosen || busy;
  if (menu.hidden) return;
  const [height, ground, built, salt] = view.state.tiles[chosen];
  const title = make("h3", `${chosen} · ${built === "tower" ? "lighthouse" : built || ground} `);
  title.append(make("span", `height ${height}${salt ? `, salty: no field for ${salt} more night${salt > 1 ? "s" : ""}` : ""}`));
  menu.replaceChildren(title);
  const reached = view.covered.findIndex((names, n) => n >= view.state.night && names.includes(chosen));
  if (reached >= 0) menu.append(make("p", `The tide of night ${reached + 1} covers it, as things stand.`, "wet"));
  const highest = Math.max(...view.state.nights.slice(view.state.night).map(([tide]) => tide));
  if (!view.jobs[chosen].dyke) {
    const enough = view.state.tiles[chosen][0] >= highest;
    menu.append(make("p", enough ? `No tide to come is above ${highest}: high enough.` : `The highest tide to come is ${highest}.`));
  }
  // A job that is only too dear stays in sight, greyed out. One that makes no sense here is left out.
  const open = Object.entries(view.jobs[chosen]).filter(([, why]) => !why || why.includes("costs"));
  open.forEach(([job, why]) => {
    const floor = job === "house" && built === "house";
    const button = make("button", `${KEYS.indexOf(job) + 1}  ${floor ? "Second floor" : JOBS[job][0]}`);
    button.append(make("small", floor ? `${view.floor.timber} timber, ${view.floor.beds} more beds` : JOBS[job][1](view.yields)));
    button.disabled = Boolean(why);
    button.onclick = () => give(job, chosen);
    menu.append(button);
  });
  if (!open.length) menu.append(make("p", view.state.idle ? "Nothing to do here." : "Nobody is idle. Time to sleep."));
  const [x, y] = scene.tops[chosen];
  const left = fit.x + (x + SIZE) * fit.scale + 6;
  const flip = left + 244 > innerWidth ? fit.x + (x - SIZE) * fit.scale - 242 : left;
  menu.style.left = `${Math.max(8, flip)}px`;
  const under = innerWidth <= 860;
  if (under) menu.style.left = `${Math.max(8, Math.min(fit.x + x * fit.scale - 118, innerWidth - 244))}px`;
  const row = fit.y + y * fit.scale + (under ? SIZE * fit.scale : -30);
  const panel = document.querySelector("footer").getBoundingClientRect();
  const floor = panel.top < 60 ? innerHeight : panel.top;
  menu.style.top = `${Math.max(8, Math.min(row, floor - menu.offsetHeight - 8))}px`;
}

function showTides() {
  const { nights, night: tonight } = view.state;
  $("tides").replaceChildren(...nights.map(([tide, gale], n) => {
    const cell = make("button", undefined, `night${n < tonight ? " past" : n === tonight ? " now" : ""}${n + 1 === view.ship.night ? " great" : ""}`);
    cell.title = `Night ${n + 1}: tide ${tide}${gale ? `, gale from the ${gale}` : ""}` +
      (n + 1 === view.ship.night ? ", and the great ship passes" : "");
    cell.setAttribute("aria-label", cell.title);
    if (gale) cell.append(make("span", ARROWS[gale], "gale"));
    cell.append(make("b", tide));
    const bar = make("i");
    bar.style.height = `${tide * 9}px`;
    cell.append(bar, make("span", (n + 1) % 2 ? n + 1 : "\u00a0"));
    if (n >= tonight) {
      cell.onfocus = () => { peek = n; };
      cell.onblur = () => { peek = null; };
    }
    return cell;
  }));
}

let folded = false;
// Sleep asks once before it costs something that a player may not have seen.
let sure = false;
$("later").onclick = () => { folded = true; refresh(); };
$("master").querySelector("h2").onclick = () => { folded = !folded; refresh(); };

let passed = -1;
$("pass").onclick = () => { passed = view.state.night; refresh(); };
$("beacon").onclick = () => give("beacon");

function showShip() {
  const { today, lit, people, timber, refused, beds_free: free } = view.ship;
  $("ship").hidden = busy || !today || lit || passed === view.state.night || !$("master").hidden;
  $("ship").querySelector("p").textContent = `${people} people would come ashore at once, with ${view.ship.food} food. ` +
    `${free > 0 ? `${free} beds are free` : "No bed is free"}, and there is food for ${view.state.food}.`;
  $("beacon").querySelector("small").textContent = refused || `${timber} timber and one job`;
  $("beacon").disabled = Boolean(refused);
}

function showMaster() {
  const { offer, status } = view.state;
  $("master").hidden = busy || !offer.length || status !== "playing";
  $("master").classList.toggle("folded", folded);
  const { masters, met } = view.state;
  const pair = masters.slice(2 * met, 2 * met + 2);
  $("master").querySelector("p").textContent = met < 3
    ? `Learn one craft for the whole island. The other comes back later.${pair.length ? ` The next master teaches ${pair.join(" or ")}.` : ""}`
    : "The last master. Learn one of the two crafts that you refused, and do without the other.";
  $("master").querySelector("div").replaceChildren(...offer.map((craft) => {
    const button = make("button", craft);
    button.append(make("small", view.crafts[craft]));
    button.onclick = () => give("learn", null, craft);
    return button;
  }));
}

function idleText(idle, fields) {
  if (!idle) return fields ? "Nobody is idle to tend the fields" : "Everyone is busy";
  if (!fields) return `${idle} idle`;
  if (idle <= fields) return idle > 1 ? `${idle} idle, to tend the fields` : "1 idle, to tend a field";
  return `${idle} idle: ${fields} to tend the field${fields > 1 ? "s" : ""}`;
}

function refresh() {
  const { state, beds, goal } = view;
  const over = state.status !== "playing";
  const fields = Object.values(state.tiles).filter((t) => t[2] === "field").length;
  $("goal").textContent = over ? "The last morning" : `Day ${state.night + 1} of ${state.nights.length}`;
  $("next").textContent = view.next && `Next: ${view.next}`;
  const stores = [
    ["People", state.hands, `goal ${goal}, ${beds} beds`],
    ["Food", state.food, `+${view.food} −${state.hands} a day`],
    ["Timber", state.timber, ""],
    ["Stone", state.stone, ""],
    ["Lighthouse", state.stages, `stages, ${Math.floor(state.stages / 3)} a night`],
    ["Ships home", state.ships, ""],
    ...(state.known.length ? [["Crafts", "", state.known.join(", ")]] : []),
  ];
  $("stores").replaceChildren(...stores.flatMap(([label, value, note]) => {
    const dd = make("dd", `${value} `);
    dd.append(make("small", note));
    if (value === "") dd.className = "words";
    return [make("dt", label), dd];
  }));
  $("idle").textContent = over ? "" : idleText(state.idle, fields);
  $("ahead").textContent = view.ahead && `If you sleep now: ${view.ahead}`;
  $("comb").querySelector("small").textContent = `+${view.yields.comb} timber`;
  showMaster();
  showShip();
  $("comb").disabled = busy || over || !state.idle;
  $("sleep").disabled = busy || over;
  $("rest").hidden = over || view.rest < 2;
  $("rest").disabled = busy;
  $("rest").querySelector("small").textContent = `${view.rest} quiet nights`;
  $("undo").disabled = busy || !view.can_undo;
  $("new").disabled = busy;
  const idleFields = Math.max(0, fields - state.idle);
  const risk = over ? 0 : view.covered[state.night].length;
  $("tonight").textContent = over ? "" : idleFields ? `${idleFields} field${idleFields > 1 ? "s" : ""} untended` : risk ? `tide covers ${risk} land tile${risk > 1 ? "s" : ""}` : "all land stays dry";
  showTides();
  resize();
  showMenu();
}

function accept(next) {
  view = next;
  scene = view.scene;
  refresh();
}

let newsTimer = 0;
function tell(text, stay = 6000) {
  clearTimeout(newsTimer);
  $("news").textContent = text;
  newsTimer = setTimeout(() => { $("news").textContent = ""; }, stay);
}

async function give(name, tile, craft) {
  if (busy) return;
  const waiting = view.state.offer.length ? "A master is waiting for your choice." : "";
  if (name === "sleep" && (waiting || view.loss) && !sure) {
    sure = true;
    if (waiting) folded = false;
    refresh();
    tell(`${[waiting, view.loss].filter(Boolean).join(" ")} Sleep again if that is what you want.`);
    return;
  }
  sure = false;
  busy = true;
  skip = false;
  refresh();
  if (name === "sleep" && !calm) tell("Click or press a key to skip the night.", 2500);
  try {
    const reply = await send(name === "rest" ? "/api/rest" : "/api/order", { name, ...(tile && { tile }), ...(craft && { craft }) });
    for (const frame of calm ? [] : reply.frames) {
      if (skip) break;
      scene = frame;
      await new Promise((done) => setTimeout(done, FRAME_MS));
    }
    if (name === "sleep") {
      chosen = null;
      folded = false;
    }
    busy = false;
    accept(reply.view);
    if (name === "sleep" || reply.message) tell(reply.message);
    if (reply.changed && view.state.status !== "playing") finish();
  } catch (error) {
    tell(String(error.message ?? error));
  } finally {
    busy = false;
    refresh();
  }
}

function finish() {
  const { state, goal } = view;
  const won = state.status === "won";
  const [title, text] = [$("end").querySelector("h2"), $("end").querySelector("p")];
  const mark = view.marks.filter(([needed]) => needed <= state.hands).at(-1);
  const further = view.marks.find(([needed]) => needed > state.hands);
  title.textContent = mark ? `${mark[1][0].toUpperCase()}${mark[1].slice(1)}.` : state.hands ? "Too few stayed." : "The island is empty.";
  text.textContent = `${state.hands} people woke up on the last morning. You needed ${goal}. ` +
    `${state.ships} ships came home by your light.` +
    (further ? ` With ${further[0]} people it would have been ${further[1]}.` : "");
  $("end").returnValue = "";
  $("end").showModal();
}

async function restart(seed) {
  chosen = null;
  accept(await send("/api/reset", { seed }));
  tell(`Island number ${view.seed}`);
}

async function undo() {
  if (busy || !view.can_undo) return;
  accept(await send("/api/undo", {}));
}

const fresh = () => restart(Math.floor(Math.random() * 100000));
$("comb").onclick = () => give("comb");
$("sleep").onclick = () => give("sleep");
$("rest").onclick = () => give("rest");
$("undo").onclick = undo;
$("new").onclick = fresh;
function explain() {
  $("rules").classList.remove("brief");
  if (!$("rules").open) $("rules").showModal();
}

// The bars are narrow on a phone, so a finger may slide along the whole table.
function pickNight(event) {
  const { left, width } = $("tides").getBoundingClientRect();
  const count = view.state.nights.length;
  const n = Math.max(0, Math.min(count - 1, Math.floor(((event.clientX - left) / width) * count)));
  peek = n >= view.state.night ? n : null;
  if (event.pointerType === "touch") tell($("tides").children[n].title, 2500);
}
$("tides").onpointerdown = (event) => {
  $("tides").setPointerCapture(event.pointerId);
  if (!busy) pickNight(event);
};
$("tides").onpointermove = (event) => { if (!busy) pickNight(event); };
$("tides").onpointerleave = $("tides").onpointerup = $("tides").onpointercancel = () => { peek = null; };
$("help").onclick = $("more").onclick = explain;
// The title has the focus, so that a small screen starts at the top. Enter still means Start.
$("rules").querySelector("h2").onkeydown = (event) => { if (event.key === "Enter") $("rules").close(); };
$("end").onclose = () => {
  if ($("end").returnValue === "again") restart(view.seed);
  if ($("end").returnValue === "new") fresh();
};
canvas.onpointermove = (event) => { if (scene) hover = tileAt(event.clientX, event.clientY); };
canvas.onpointerleave = () => { hover = null; };
canvas.onclick = (event) => {
  if (busy || !scene) return;
  const found = tileAt(event.clientX, event.clientY);
  chosen = found === chosen ? null : found;
  showMenu();
};

function move(dx, dy) {
  const from = scene.tops[chosen ?? "E5"];
  if (!chosen) { chosen = "E5"; return showMenu(); }
  let best = null, least = Infinity;
  for (const [name, [x, y]] of Object.entries(scene.tops)) {
    const along = (x - from[0]) * dx + (y - from[1]) * dy, across = Math.abs((x - from[0]) * dy) + Math.abs((y - from[1]) * dx);
    if (along > 12 && along + across * 1.6 < least) { best = name; least = along + across * 1.6; }
  }
  if (best) chosen = best;
  showMenu();
}

function press(job) {
  if (!chosen) return tell("Choose a tile first.", 2500);
  const why = view.jobs[chosen][job];
  if (why) tell(why.replace("tower costs", "A lighthouse stage costs"), 3500);
  else give(job, chosen);
}

addEventListener("pointerdown", () => { skip = true; });
addEventListener("keydown", (event) => {
  if (busy && !event.repeat) { skip = true; event.preventDefault(); return; }
  if (busy || !view || document.querySelector("dialog[open]") || event.ctrlKey || event.metaKey || event.altKey) return;
  const arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  if (event.key in arrows) { event.preventDefault(); move(...arrows[event.key]); return; }
  if (/^[1-6]$/.test(event.key)) { press(KEYS[event.key - 1]); return; }
  const onButton = event.target instanceof HTMLButtonElement;
  if (event.key === " " && !onButton && !$("sleep").disabled) { event.preventDefault(); give("sleep"); }
  if (event.key === "c" && !$("comb").disabled) give("comb");
  if (event.key === "z") undo();
  if (event.key === "h") explain();
  if (event.key === "Escape") { chosen = null; showMenu(); }
});
addEventListener("resize", () => { resize(); if (view) showMenu(); });

resize();
accept(await send("/api/view"));
$("want").textContent = view.goal;
if (view.state.night === 0 && !view.can_undo) $("rules").showModal();
requestAnimationFrame(draw);
