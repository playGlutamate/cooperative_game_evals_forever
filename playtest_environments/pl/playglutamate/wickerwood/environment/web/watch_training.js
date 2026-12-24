"use strict";
// Shows a training while it goes on: every walk of a round as a thread up the wood, and the cards that the walker takes, as
// they change places on their shelf. All of it is read from the trainer's file. Words reach the page as text only.

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const { html, ...rest } = props, e = Object.assign(document.createElement(tag), rest); if (html) e.innerHTML = html; e.append(...kids.filter(Boolean)); return e; };
const art = (html, className = "") => el("span", { html, className, ariaHidden: "true" }); // only ever pictures from art.js
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const book = JSON.parse($("book").textContent), FLOORS = 20;
const many = (n) => n.toLocaleString("en"), share = (a, b) => (b ? Math.round((a / b) * 100) : 0);

// --- what is known ---

const told = { run: "", next: 0, start: null, rounds: [], test: null, stop: null, age: 0 };
let chosen = null; // the round that somebody has picked, or null for the newest
const shown = () => told.rounds[(chosen ?? told.rounds.length) - 1];
// The shelf and the bundle can tell of a round only once it is over.
const finished = () => told.rounds.slice(0, chosen ?? undefined).findLast((r) => r.line);

function hear(line, live) {
  if (line.kind === "start") told.start = line;
  else if (line.kind === "walks") {
    let round = told.rounds[line.round - 1];
    told.stop = told.test = null;
    if (!round) { round = told.rounds[line.round - 1] = { number: line.round, walks: [], line: null }; if (!chosen) climb.clear(); }
    for (const [lanes, by] of line.walks) { const walk = { lanes, by, place: round.walks.length }; round.walks.push(walk); if (shown() === round) climb.send(walk, live); }
  } else if (line.kind === "round") told.rounds[line.round - 1].line = line;
  else told[line.kind] = line;
}

// --- the climb ---

const climb = {
  canvas: $("walks"), still: document.createElement("canvas"), moving: [], ends: [], running: false,
  // Where a walk is on a floor. Its own place across is spread evenly, and the three lanes bend it a little.
  at(walk, floor) {
    const spread = (walk.place * 0.6180339887) % 1, lane = floor > 0 ? Number(walk.lanes[floor - 1] ?? 1) - 1 : 0, jitter = ((walk.place * 0.7548776662) % 1) - 0.5;
    const last = floor === walk.lanes.length, high = floor + (last || floor > FLOORS ? jitter * 0.72 : 0);
    return [this.left + (0.04 + 0.92 * spread) * this.wide + lane * this.wide * 0.028, this.y(high)];
  },
  y(floor) { return this.high - 16 - (floor / (FLOORS + 1.4)) * (this.high - 24); },
  size() {
    const box = this.canvas.parentElement.getBoundingClientRect(), dots = Math.min(2, devicePixelRatio || 1);
    Object.assign(this, { left: 34, wide: box.width - 46, high: box.height, dots });
    for (const c of [this.canvas, this.still]) { c.width = Math.round(box.width * dots); c.height = Math.round(box.height * dots); }
    this.pen = this.canvas.getContext("2d"); this.old = this.still.getContext("2d");
    for (const pen of [this.pen, this.old]) pen.scale(dots, dots);
    $("floors").replaceChildren(...Array.from({ length: FLOORS }, (_, i) => el("li", { style: `top:${this.y(i + 1)}px`, textContent: i + 1 })));
    $("lost").style.top = `${this.y(FLOORS)}px`;
    this.show();
  },
  clear() { this.moving = []; this.ends = []; this.old.clearRect(0, 0, 9999, 9999); this.draw(); },
  show() { this.clear(); for (const walk of shown()?.walks ?? []) this.send(walk, false); this.draw(); },
  send(walk, live) {
    if (live && !calm) { this.moving.push({ walk, from: performance.now() + Math.random() * 500 }); this.go(); } else this.settle(walk);
  },
  thread(pen, walk, upto) {
    const points = [], floors = walk.lanes.length + (walk.by ? 0 : 1), whole = Math.min(floors, Math.floor(upto));
    for (let f = 0; f <= whole; f++) points.push(this.at(walk, f));
    if (whole < floors) { const [a, b] = [this.at(walk, whole), this.at(walk, whole + 1)], t = upto - whole; points.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
    pen.beginPath(); pen.moveTo(...points[0]);
    for (let i = 1; i < points.length; i++) { const [a, b] = [points[i - 1], points[i]], mid = (a[1] + b[1]) / 2; pen.bezierCurveTo(a[0], mid, b[0], mid, b[0], b[1]); }
    pen.stroke();
    return points.at(-1);
  },
  settle(walk) {
    const pen = this.old, won = !walk.by;
    pen.lineWidth = 1; pen.strokeStyle = won ? "rgba(200,224,110,.26)" : "rgba(232,186,110,.3)";
    const [x, y] = this.thread(pen, walk, 99);
    this.light(pen, x, y, won ? "#d8f07a" : "#ff8a3c"); this.ends.push({ x, y, walk });
  },
  light(pen, x, y, colour) {
    pen.globalCompositeOperation = "lighter"; pen.fillStyle = colour;
    pen.globalAlpha = 0.16; pen.beginPath(); pen.arc(x, y, 6, 0, 7); pen.fill();
    pen.globalAlpha = 0.95; pen.beginPath(); pen.arc(x, y, 1.9, 0, 7); pen.fill();
    pen.globalAlpha = 1; pen.globalCompositeOperation = "source-over";
  },
  go() { if (!this.running) { this.running = true; requestAnimationFrame(() => this.frame()); } },
  frame() {
    const now = performance.now(), left = [];
    this.moving = this.moving.filter((m) => { m.upto = Math.max(0, (now - m.from) / 62); if (m.upto < m.walk.lanes.length + (m.walk.by ? 0 : 1)) { left.push(m); return true; } this.settle(m.walk); return false; });
    this.draw(); this.running = false;
    if (left.length) this.go();
  },
  draw() {
    const pen = this.pen;
    pen.clearRect(0, 0, 9999, 9999); pen.drawImage(this.still, 0, 0, this.still.width / this.dots, this.still.height / this.dots);
    pen.lineWidth = 1.3; pen.strokeStyle = "rgba(255,226,160,.55)";
    for (const { walk, upto } of this.moving) if (upto) { const [x, y] = this.thread(pen, walk, upto); this.light(pen, x, y, "#fff3c4"); }
  },
  near(event) {
    const box = this.canvas.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    let best = null, far = 14 ** 2;
    for (const end of this.ends) { const d = (end.x - x) ** 2 + (end.y - y) ** 2; if (d < far) { far = d; best = end.walk; } }
    return best;
  },
};
const fate = (walk) => (walk.by ? `fell on floor ${walk.lanes.length} to the ${book.foes[walk.by].replace(/^The /, "")}` : "beat the Feller");

// The wood behind the climb: a year from the bottom to the top, at night, so that the lights are seen.
function trees() {
  const names = ["winter", "autumn", "summer", "spring"], bands = names.map((n, i) => `<stop offset="${(i + 0.5) / 4}" stop-color="${SEASON[n].near}"/>`).join("");
  const trunk = (x, w, tone) => `<path d="M${x} -10C${x + 14} 260 ${x - 12} 560 ${x - w} 1010H${x + w * 2}C${x + w} 560 ${x + w + 10} 260 ${x + w} -10Z" fill="${tone}"/>`;
  const leaves = Array.from({ length: 90 }, (_, i) => { const x = (i * 137.5) % 600, y = (i * 311) % 1000; return leaf(x, y, 0.9, (i * 47) % 360, SEASON[names[Math.min(3, Math.floor(y / 250))]].leaf); }).join("");
  return `<svg viewBox="0 0 600 1000" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="year" x2="0" y2="1">${bands}</linearGradient></defs><rect width="600" height="1000" fill="url(#year)"/>${[40, 150, 265, 390, 520].map((x) => trunk(x, 26, "#0003")).join("")}${[95, 330, 470].map((x) => trunk(x, 40, "#0005")).join("")}<g opacity=".55">${leaves}</g><rect width="600" height="1000" fill="#15132c" opacity=".68"/></svg>`;
}

// --- the shelf ---

const cards = new Map(Object.entries(book.cards).filter(([key, c]) => !["starter", "junk"].includes(c.rarity) && !key.endsWith("+")).map(([key, c]) => {
  const often = el("b"), e = el("div", { className: "card", title: `${c.name}: ${c.does.join("; ")}${c.bloom.length ? `. In ${c.season} also: ${c.bloom.join("; ")}` : ""}` }, art(picture(key, c.season), "picture"), el("strong", { textContent: c.name }), often);
  e.dataset.season = c.season || "none";
  return [key, { e, often }];
}));
function shelve() {
  const line = finished()?.line, box = $("cards"), wide = box.clientWidth, across = wide > 560 ? 7 : 4, step = wide / across, tall = wide > 560 ? 101 : 108;
  // Until something is learned they stand in the order of the book.
  const often = (key) => { const [taken, offered] = line?.cards[key] ?? [0, 0]; return offered ? taken / offered : -1; };
  const order = [...cards.keys()].sort((a, b) => (line ? often(b) - often(a) : 0));
  order.forEach((key, i) => {
    const { e, often: text } = cards.get(key), n = often(key);
    e.style.width = `${step - 8}px`; e.style.transform = `translate(${(i % across) * step + 4}px, ${Math.floor(i / across) * tall}px)`;
    e.classList.toggle("left", line !== undefined && n < 0.25); text.textContent = line && n >= 0 ? Math.round(n * 100) : "–";
  });
  const rows = Math.ceil(order.length / across);
  box.style.height = `${rows * tall}px`;
  for (const old of box.querySelectorAll(".board")) old.remove();
  for (let row = 1; row <= rows; row++) box.prepend(el("i", { className: "board", style: `top:${row * tall - 9}px` }));
}

// --- the rest ---

function bundle() {
  const round = finished(), line = round?.line;
  $("watch").hidden = !line;
  $("deck-title").textContent = "What the last walk of a round had with it";
  if (!line) { $("bundle").replaceChildren(); return; }
  const counts = new Map(), last = round.walks.at(-1);
  for (const key of line.last.bundle) counts.set(key, (counts.get(key) ?? 0) + 1);
  $("deck-title").textContent = `The last walk of round ${round.number} ${fate(last)}, with ${line.last.bundle.length} cards`;
  const name = (key) => book.cards[key].name, own = [...counts].sort(([a], [b]) => (book.cards[a].rarity === "starter") - (book.cards[b].rarity === "starter") || name(a).localeCompare(name(b)));
  $("bundle").replaceChildren(...own.map(([key, n]) => el("span", { className: "tile" }, art(picture(key, book.cards[key].season), "picture"), n > 1 && el("b", { textContent: `×${n}` }), el("small", { textContent: name(key) }))),
    ...line.last.charms.map((key) => el("span", { className: "tile charm", title: book.charms[key].words }, art(sign(key), "picture"), el("small", { textContent: book.charms[key].name }))));
  $("watch").onclick = () => watch(round, last);
}
// From the weakest to the strongest, as the game has them.
const foes = new Map(Object.entries(book.foes).map(([kind, name]) => { const often = el("b"); return [kind, { often, e: el("li", {}, art(body(kind)), often, el("strong", { textContent: name.replace(/^(The|Walking) /, "") })) }]; }));
function fights() {
  const line = finished()?.line;
  for (const [kind, { e, often }] of foes) {
    const [won, met] = line?.foes[kind] ?? [0, 0], part = share(won, met);
    e.style.setProperty("--life", met ? 0.25 + 0.75 * (part / 100) : 0.25); often.textContent = met ? part : "–";
    e.title = met ? `It won ${many(won)} of ${many(met)} fights` : "It has not met this foe yet";
  }
}
function chart() {
  const planned = Math.max(told.start?.rounds ?? 0, told.rounds.length), newest = told.rounds.length;
  $("rounds").replaceChildren(...Array.from({ length: planned }, (_, i) => {
    const line = told.rounds[i]?.line, part = line ? share(line.won, line.walks) : 0, now = i + 1 === (chosen ?? newest), newestDone = i + 1 === (chosen ?? told.rounds.filter((r) => r.line).length);
    const b = el("button", { type: "button", disabled: !told.rounds[i], ariaLabel: line ? `Round ${i + 1}: ${part} of 100 walks beat the Feller` : `Round ${i + 1}` }, el("i", { style: `height:${line ? Math.max(3, part * 0.78) : 0}%` }), newestDone && line && el("b", { textContent: part, style: `bottom:${part * 0.78}%` }), el("small", { textContent: planned <= 24 || !((i + 1) % 5) ? i + 1 : "" }));
    b.setAttribute("aria-pressed", now); b.title = b.ariaLabel;
    b.onclick = () => { chosen = i + 1 === newest ? null : i + 1; climb.show(); draw(); $("rounds").children[i]?.focus(); };
    return b;
  }));
}
function words() {
  const round = shown(), { test, stop, start } = told;
  if (!round) return;
  const won = round.walks.filter((w) => !w.by).length, all = round.walks.length, over = test && chosen === null;
  $("now").textContent = over ? `In ${many(test.walks)} new woods, it beat the Feller ${many(test.won)} times` : `Round ${round.number} of ${start.rounds}: ${many(won)} of ${many(all)} walks beat the Feller`;
  const clock = (s) => (s < 90 ? `${Math.round(s)} seconds` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`);
  $("more").textContent = over ? `It trained for ${clock(told.rounds.at(-1).line.seconds)}, in none of these woods.${test.shipped ? ` The bot that we ship wins ${many(test.shipped)} of the same ${many(test.walks)}.` : ""} To train it further: ${test.further}`
    : !chosen && round.line && round.number === start.rounds ? "Trained. Now it walks through new woods, without trying things out."
    : stop ? `Stopped. To go on: ${stop.further}` : told.age > 60 && !test ? "Nothing new has come for a minute. Is the training still running?"
    : round.number === 1 ? "It knows the rules and nothing else. Not even that a hit is better than none." : chosen ? "An earlier round. The last bar goes back to the newest." : "It learns from every walk. It also tries things out, and that costs some walks.";
  const by = new Map(); for (const { by: who } of round.walks) if (who) by.set(who, (by.get(who) ?? 0) + 1);
  const [worst] = [...by].sort((a, b) => b[1] - a[1]);
  $("way").textContent = `Each thread is a walk, and each light is where it ended. ${worst ? `Most fell to the ${book.foes[worst[0]].replace(/^The /, "")}: ${many(worst[1])}. ` : ""}Pick a light to watch that walk.`;
}
function draw() { climb.draw(); chart(); words(); shelve(); bundle(); fights(); }

function watch(round, walk) {
  $("film-title").textContent = `Walk ${walk.place + 1} of round ${round.number} ${fate(walk)}`;
  $("frame").src = `/walk?round=${round.number}&walk=${walk.place}`; $("film").showModal();
}
$("frame").addEventListener("load", () => {
  // The film's own page has the controls. It starts by itself, four times as fast.
  const inside = $("frame").contentDocument, begin = (tries) => { if (!$("film").open || !inside?.body) return; if (inside.documentElement.dataset.ready !== "yes") { if (tries) setTimeout(begin, 100, tries - 1); return; } const pace = inside.getElementById("pace"); pace.click(); pace.click(); inside.getElementById("play").click(); };
  if ($("film").open) begin(50);
});
$("film").addEventListener("close", () => { $("frame").src = "about:blank"; });
climb.canvas.addEventListener("click", (e) => { const walk = climb.near(e); if (walk) watch(shown(), walk); });
climb.canvas.addEventListener("pointermove", (e) => { const walk = climb.near(e); climb.canvas.style.cursor = walk ? "pointer" : ""; climb.canvas.title = walk ? `Walk ${walk.place + 1} ${fate(walk)}` : ""; });

// The first rounds take a second each, too short to see. So each is on the page for a while, and the page is a little behind.
const LEAST = 4500, waiting = [];
let since = -LEAST, timer = 0;
function tellOn() {
  clearTimeout(timer);
  let heard = false;
  while (waiting.length) {
    const line = waiting[0], next = line.round > told.rounds.length || line.kind === "test", left = since + LEAST - performance.now();
    if (next && told.rounds.length && left > 0) { timer = setTimeout(tellOn, left); break; }
    if (next) since = performance.now();
    hear(waiting.shift(), true); heard = true;
  }
  if (heard) draw();
}

async function listen() {
  let pause = 500;
  try {
    const answer = await fetch(`/news?after=${told.next}&run=${told.run}`), news = await answer.json();
    if (!answer.ok) throw new Error(news.error);
    $("alert").textContent = "";
    const fresh = news.run !== told.run || news.from < told.next;
    if (fresh) { waiting.length = 0; Object.assign(told, { rounds: [], test: null, stop: null }); chosen = null; climb.clear(); }
    // What was there before the page was opened is shown as it is, and only news climbs. A training that has just begun is news.
    const young = !news.lines.some((l) => l.kind === "round" && l.seconds > 20);
    if (fresh && !young) for (const line of news.lines) hear(line, false); else waiting.push(...news.lines);
    Object.assign(told, { run: news.run, next: news.next, age: news.age });
    if (!waiting.length || news.age > 60) draw();
    tellOn();
    if (told.test || told.stop) pause = 2000;
  } catch (error) { $("alert").textContent = error instanceof TypeError ? "The training has stopped answering. Is it still running?" : error.message; pause = 2000; }
  setTimeout(listen, pause);
}

$("patterns").innerHTML = patterns(); $("title").innerHTML = title();
$("wood").prepend(art(trees(), "trees")); $("lost").append(art(body("feller")));
$("cards").append(...[...cards.values()].map(({ e }) => e)); $("foes").append(...[...foes.values()].map(({ e }) => e));
climb.size(); draw();
new ResizeObserver(() => { climb.size(); shelve(); }).observe($("wood"));
listen();
