"use strict";
// Draws what `view.py` tells, and sends back the number of a pick. Words from the game reach the page as text.

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const { data, html, ...rest } = props, e = Object.assign(document.createElement(tag), rest);
  if (html) e.innerHTML = html; // only ever pictures from art.js
  Object.assign(e.dataset, data);
  e.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return e;
};
const art = (html, className = "") => el("span", { html, className, ariaHidden: "true" });
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((done) => setTimeout(done, calm ? 0 : ms));
const PLACES = { fight: "A fight", elite: "A hard fight, with a charm to win", rest: "A place to rest", market: "A market", charm: "A charm", boss: "The Feller" };
const HINTS = {
  vigour: "Adds to every hit", roots: "Guard that comes back every turn", thorns: "Hurts a foe for each hit it lands, this turn", damp: "Hits a quarter less hard", cracked: "Hits on you do half as much again",
  burrs: "Loses this much bark after it acts, then has 1 less", brittle: "Takes half as much again from hits", chilled: "Hits a quarter less hard",
};
const INTENT = { hit: "hits", guard: "guards", vigour: "grows vigour", damp: "makes you damp", cracked: "cracks your bark", mud: "throws Mud" };

let book, now, chosen = null, busy = false, turned = 0;
// Set while a recorded walk plays: then nobody can pick, and the buttons show what was picked.
let watching = null;

async function ask(path, body) {
  const answer = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await answer.json();
  if (!answer.ok) throw new Error(data.error);
  return data;
}
function tell(text, long = 2600) { $("say").textContent = text; $("say").classList.add("on"); clearTimeout(tell.timer); tell.timer = setTimeout(() => $("say").classList.remove("on"), long); }

async function pick(option) {
  if (watching || busy || !option) return;
  busy = true; chosen = null; $("say").classList.remove("on");
  try {
    const before = now, after = await ask("/api/pick", { number: option.number });
    await act(option, before, after);
    now = after; draw();
    settle(before, after);
  } catch (error) { tell(error instanceof TypeError ? "The game has stopped answering. Is it still running?" : error.message); }
  busy = false;
}
async function again() {
  if (now.phase !== "won" && now.phase !== "lost" && now.floor > 0 && !confirm("Leave this wood? The walk so far is lost.")) return;
  now = await ask("/api/new", {}); chosen = taught = null; draw();
}

// --- small pieces ---

const words = (list) => list.join("; ").replace(/^./, (c) => c.toUpperCase());
function card(key, { count = 1, option = null, options = null, price = 0, small = false } = {}) {
  const c = book.cards[key], fight = now.fight, blooms = fight && c.season === fight.season;
  const usable = Boolean(option || options?.length);
  const e = el(usable ? "button" : "div", { className: `card ${small ? "small" : ""} ${blooms ? "blooms" : ""} ${usable ? "" : "idle"}`, data: { card: key, season: c.season || "none", rarity: c.rarity } },
    el("span", { className: "cost", title: `${c.cost} sap` }, art(sign("sap")), el("b", { textContent: c.cost })),
    art(picture(key, c.season), "picture"), el("strong", { textContent: c.name }),
    el("span", { className: "does", textContent: c.does.length ? words(c.does) : "Does nothing" }),
    c.season && el("span", { className: "bloom" }, el("em", { textContent: `Blooms in ${c.season}` }), el("span", { textContent: words(c.bloom) })),
    c.once && el("span", { className: "once", textContent: "Once a fight" }),
    count > 1 && el("span", { className: "count", textContent: `×${count}` }), price > 0 && el("span", { className: "price" }, art(sign("acorn")), String(price)));
  if (option) e.dataset.number = option.number;
  if (usable) { e.type = "button"; e.addEventListener("click", () => (option ? pick(option) : choose(key, e))); }
  return e;
}
const chip = (name, value) => value > 0 && el("li", { title: HINTS[name] ?? "", data: { mark: name }, style: `--mark:${MARKS[name]}` }, el("b", { textContent: value }), ` ${name}`);
const barkBar = (bark, most, guard = 0) => el("div", { className: "bark", role: "img", ariaLabel: `${bark} of ${most} bark${guard ? `, ${guard} guard` : ""}` },
  el("i", { style: `width:${(bark / most) * 100}%` }), el("span", { textContent: `${bark} / ${most}` }), guard > 0 && el("b", { className: "guard" }, art(sign("guard")), String(guard)));
function pileButton(name, cards, note) {
  const total = cards.reduce((sum, [, n]) => sum + n, 0);
  const b = el("button", { type: "button", className: "pile" }, el("b", { textContent: total }), ` ${name}`);
  b.addEventListener("click", () => openBook(name === "to draw" ? "Still to draw" : "Put aside", el("p", { textContent: note }), el("div", { className: "row" }, ...cards.map(([key, count]) => card(key, { count, small: true })))));
  return b;
}
function openBook(heading, ...kids) { $("book-text").replaceChildren(el("h2", { textContent: heading }), ...kids); $("book").showModal(); }
const optionsFor = (test) => now.options.filter(test);

// --- the fight ---

// On a narrow screen the cards of a hand overlap. The first tap lifts one to be read, and the second plays it.
const narrow = matchMedia("(max-width: 760px), (max-height: 480px)");
function lift(e) { for (const c of document.querySelectorAll(".hand .card")) c.classList.toggle("lifted", c === e && !c.classList.contains("lifted")); }
function choose(key, e) {
  if (watching || busy) return;
  if (e && narrow.matches && !e.classList.contains("lifted")) { lift(e); chosen = null; mark(); if (optionsFor((o) => o.card === key).length > 1) chosen = key; mark(); return; }
  const ways = optionsFor((o) => o.does === "play" && o.card === key);
  if (ways.length === 1) { pick(ways[0]); return; }
  chosen = chosen === key ? null : key;
  mark();
}
function mark() {
  for (const c of document.querySelectorAll(".hand .card")) c.classList.toggle("chosen", c.dataset.card === chosen);
  for (const f of document.querySelectorAll(".foe")) f.classList.toggle("target", chosen !== null);
  if (chosen) tell("Now pick a foe");
}
function aim(place) { if (chosen) pick(optionsFor((o) => o.does === "play" && o.card === chosen && o.foe === place)[0]); }

function intent({ does, amount, times }) {
  if (does === "hit") return el("span", { className: "blow", title: `hits for ${amount}${times > 1 ? `, ${times} times` : ""}` }, art(sign("fight")), el("b", { textContent: times > 1 ? `${amount} × ${times}` : amount }));
  return el("span", { textContent: `${INTENT[does]}${does === "mud" && amount === 1 ? "" : ` ${amount}`}` });
}
function foe(f) {
  const e = el("button", { type: "button", className: "foe", data: { place: f.place, kind: f.kind }, ariaLabel: `${f.name}, ${f.bark} of ${f.max_bark} bark` },
    el("span", { className: "intent" }, ...f.now.map(intent)), art(body(f.kind), "body"), barkBar(f.bark, f.max_bark, f.guard),
    el("strong", { textContent: f.name }), el("ul", { className: "chips" }, ...["vigour", "burrs", "brittle", "chilled"].map((m) => chip(m, f[m]))),
    el("small", { className: "later", textContent: `Then: ${f.later.join("; then ")}` }));
  e.addEventListener("click", () => (chosen ? aim(f.place) : tell(`After this, ${f.name} will ${f.later.join("; then ")}`)));
  return e;
}
let taught = null; // the floor whose fight has told the lesson about seasons
function fightScene() {
  const f = now.fight, end = optionsFor((o) => o.does === "end")[0];
  const stage = el("section", { className: `stage ${f.foes.length > 1 ? "many" : ""}` }, art(wood(f.season, f.night), "wood"),
    el("div", { className: "walker" }, art(body("walker"), "body"), barkBar(now.bark, now.max_bark, f.guard), el("ul", { className: "chips" }, ...["vigour", "roots", "thorns", "damp", "cracked"].map((m) => chip(m, f[m])))),
    el("div", { className: "wheel", role: "img", ariaLabel: `It is ${f.season}. Next is ${nextSeason(f.season)}.` }, art(wheel()), el("p", {}, el("strong", { textContent: f.season }), el("small", { textContent: `then ${nextSeason(f.season)}` }))),
    el("div", { className: "foes" }, ...f.foes.map(foe)));
  // A new walker's cards have no season, so nothing would explain the wheel. A small screen has no room for a line.
  const plain = !watching && [...f.hand, ...f.draw, ...f.aside].every(([key]) => !book.cards[key].season);
  const lesson = `Cards that bloom in ${f.season} do more now. You have none yet`;
  if (plain && narrow.matches && f.turn === 1 && taught !== now.floor) { taught = now.floor; tell(lesson, 6000); }
  const hand = f.hand.flatMap(([key, n]) => Array.from({ length: n }, () => key));
  const sap = el("div", { className: "sap", role: "img", ariaLabel: `${f.sap} sap` }, ...Array.from({ length: Math.max(3, f.sap) }, (_, i) => art(sign("sap"), i < f.sap ? "" : "spent")));
  const row = el("div", { className: "hand", style: `--n:${hand.length}` }, ...hand.map((key, i) => {
    const c = card(key, { options: optionsFor((o) => o.does === "play" && o.card === key) }), off = i - (hand.length - 1) / 2;
    if (!c.matches("button")) c.addEventListener("click", () => narrow.matches && lift(c));
    c.style.setProperty("--i", i); c.style.setProperty("--off", off); c.style.setProperty("--n", hand.length);
    return c;
  }));
  const over = el("button", { type: "button", className: "main", textContent: "End turn" });
  over.addEventListener("click", () => pick(end));
  return [stage, el("section", { className: "table" }, el("div", { className: "tray" }, sap, el("span", { className: "turn", textContent: `Turn ${f.turn}${f.night ? ", night has fallen" : ""}. ${plain && !narrow.matches ? lesson : `${hand.length} in hand`}` }), pileButton("to draw", f.draw, "Nobody knows their order. They are listed by name."), pileButton("aside", f.aside, "These come back when no cards are left to draw."), over), row)];
}
const nextSeason = (s) => book.seasons[(book.seasons.indexOf(s) + 1) % 4];

// --- what a pick looks like ---

const at = (selector) => document.querySelector(selector);
function float(over, text, kind) {
  if (!over || calm) return;
  const box = over.getBoundingClientRect(), f = el("span", { className: `float ${kind}`, textContent: text, style: `left:${box.left + box.width / 2}px;top:${box.top + box.height * 0.35}px` });
  document.body.append(f); f.addEventListener("animationend", () => f.remove());
}
function shake(e, how = "hit") { if (!e || calm) return; e.classList.remove(how); void e.offsetWidth; e.classList.add(how); }
async function act(option, before, after) {
  if (option.does === "play") {
    const c = [...document.querySelectorAll(".hand .card")].find((x) => x.dataset.card === option.card), goal = option.foe === null ? at(".walker") : at(`.foe[data-place="${option.foe}"]`);
    if (c && goal && !calm) {
      const a = c.getBoundingClientRect(), b = goal.getBoundingClientRect();
      c.style.setProperty("--x", `${b.left + b.width / 2 - a.left - a.width / 2}px`); c.style.setProperty("--y", `${b.top + b.height / 2 - a.top - a.height / 2}px`);
      c.classList.add("thrown"); if (option.foe !== null) at(".walker")?.classList.add("lunge");
      await wait(260);
    }
    // Foes that this card felled are not in the next picture, so their end is shown in this one.
    for (const f of before.fight.foes) if (!after.fight?.foes.some((g) => g.place === f.place)) { float(at(`.foe[data-place="${f.place}"]`), `−${f.bark}`, "hurt"); at(`.foe[data-place="${f.place}"]`)?.classList.add("fallen"); await wait(420); }
  }
  if (option.does === "end") {
    for (const f of before.fight.foes) { shake(at(`.foe[data-place="${f.place}"]`), f.now.some((m) => m.does === "hit") ? "strike" : "nod"); await wait(230); }
    if (after.phase === "lost") await wait(300);
  }
}
function settle(before, after) {
  if (before.run !== after.run || after.phase === "won" || after.phase === "lost") return;
  const lost = before.bark - after.bark;
  if (lost > 0) { float(at(".walker") ?? $("self"), `−${lost}`, "hurt"); shake(at(".walker")); } else if (lost < 0) float(at(".walker") ?? $("self"), `+${-lost}`, "heal");
  if (!before.fight || !after.fight) return;
  const grown = after.fight.guard - before.fight.guard;
  if (grown > 0 && after.fight.turn === before.fight.turn) float(at(".walker"), `+${grown} guard`, "shielded");
  for (const f of after.fight.foes) {
    const old = before.fight.foes.find((g) => g.place === f.place), e = at(`.foe[data-place="${f.place}"]`);
    if (old && old.bark > f.bark) { float(e, `−${old.bark - f.bark}`, "hurt"); shake(e); } else if (old && old.guard > f.guard && after.fight.turn === before.fight.turn) { float(e, "stopped", "shielded"); shake(e, "nod"); }
  }
}

// --- the way through the wood ---

function mapScene() {
  const wide = Math.max(50, Math.min(58, (Math.min(innerWidth * 0.94, 1180) - 100) / 19)), tall = 78, X = (f) => 38 + f * wide, Y = (floor, lane) => (now.map[floor].length === 1 ? 1.5 : lane + 0.5) * tall;
  const ahead = new Map(optionsFor((o) => o.does === "go").map((o) => [o.place, o]));
  let ways = "";
  now.map.slice(0, -1).forEach((places, f) => places.forEach((p, lane) => p.to.forEach((to) => {
    const lit = f + 1 === now.floor && lane === now.place, past = f + 1 < now.floor, y1 = Y(f, lane), y2 = Y(f + 1, to), mid = (X(f) + X(f + 1)) / 2;
    ways += `<g opacity="${past ? 0.35 : 1}">${rod(`M${X(f)} ${y1}C${mid} ${y1} ${mid} ${y2} ${X(f + 1)} ${y2}`, lit ? 6 : 3.6, lit ? "ember" : "gold")}</g>`;
  })));
  const long = X(now.map.length - 1) + 44;
  const board = el("div", { className: "board", style: `width:${long}px;height:${tall * 3}px` }, art(svg(`${long} ${tall * 3}`, ways), "ways"));
  now.map.forEach((places, f) => places.forEach((p, lane) => {
    const option = f === now.floor ? ahead.get(lane) : null, here = f + 1 === now.floor && lane === now.place;
    const node = el(option ? "button" : "span", { className: `node ${option ? "open" : ""} ${here ? "here" : ""} ${f + 1 < now.floor ? "past" : ""}`, title: `Floor ${f + 1}: ${PLACES[p.kind]}`, style: `left:${X(f)}px;top:${Y(f, lane)}px`, data: { kind: p.kind } }, art(here ? body("walker") : sign(p.kind)));
    if (option) { node.type = "button"; node.dataset.number = option.number; node.ariaLabel = option.words; node.addEventListener("click", () => pick(option)); }
    board.append(node);
  }));
  const scroll = el("div", { className: "scroll", tabIndex: 0, ariaLabel: "Map" }, board);
  // An edge that fades says that the map goes on there.
  const edges = () => { scroll.classList.toggle("before", scroll.scrollLeft > 4); scroll.classList.toggle("after", scroll.scrollLeft < scroll.scrollWidth - scroll.clientWidth - 4); };
  scroll.addEventListener("scroll", edges, { passive: true }); new ResizeObserver(edges).observe(scroll);
  requestAnimationFrame(() => { scroll.scrollLeft = X(now.floor) - scroll.clientWidth * 0.35; });
  const choices = el("div", { className: "choices" }, ...[...ahead.values()].map((o) => choice(o, now.map[now.floor][o.place].kind)));
  return [el("section", { className: "sheet" }, el("h2", { textContent: now.floor ? `Floor ${now.floor} is behind you. Where to?` : "Twenty floors of willow, and the Feller at the end" }), scroll, choices, bundle())];
}
function choice(option, picture) { const b = el("button", { type: "button", className: "choice", data: { number: option.number } }, art(sign(picture)), el("span", { textContent: option.words })); b.addEventListener("click", () => pick(option)); return b; }
const bundle = () => el("details", {}, el("summary", { textContent: `Your bundle: ${now.bundle.reduce((s, [, n]) => s + n, 0)} cards` }), el("div", { className: "row" }, ...now.bundle.map(([key, count]) => card(key, { count, small: true }))));

function charmCard(key, option, price = 0) {
  const c = book.charms[key], b = el("button", { type: "button", className: "charm", data: { number: option.number } }, art(sign(key)), el("strong", { textContent: c.name }), el("span", { textContent: c.words }), price > 0 && el("span", { className: "price" }, art(sign("acorn")), String(price)));
  b.addEventListener("click", () => pick(option));
  return b;
}
const HEADINGS = { reward: "Take one with you", market: "The market", graft: "Graft which card?", prune: "Take out which card?", rest: "A place to rest" };
function offerScene() {
  const shown = [], plain = [];
  for (const o of now.options) {
    const price = o.does === "buy" ? book.prices[o.charm ? "charm" : "card"] : 0;
    if (o.charm) shown.push(charmCard(o.charm, o, price));
    else if (o.does === "graft") { const c = card(`${o.card}+`, { option: o }); c.title = o.words; shown.push(c); }
    else if (o.card) shown.push(card(o.card, { option: o, price }));
    else plain.push(choice(o, { heal: "rest", choose_graft: "growth_ring", choose_prune: "acorn", skip: "boss", leave: "market" }[o.does] ?? "charm"));
  }
  if (now.phase === "market" && !shown.length) shown.push(el("p", { textContent: "Nothing here that your acorns can pay for." }));
  const note = now.phase === "graft" ? "This is how each card would be, for good." : now.phase === "market" ? "Only what you can pay for is shown." : "";
  return [el("section", { className: "sheet" }, el("h2", { textContent: HEADINGS[now.phase] }), note && el("p", { textContent: note }), el("div", { className: "row offer" }, ...shown), el("div", { className: "choices" }, ...plain), bundle())];
}
function endScene() {
  const won = now.phase === "won", b = el("button", { type: "button", className: "main", textContent: watching ? "Watch again" : "Walk again" });
  b.addEventListener("click", () => (watching ? watching.play(0) : again()));
  return [el("section", { className: `stage end ${won ? "won" : "lost"}` }, art(wood(won ? "spring" : "winter", !won), "wood"), art(body(won ? "walker" : "feller"), "body"),
    el("div", {}, el("h2", { textContent: won ? "The Feller has fallen" : "Your bark is gone" }), el("p", { textContent: won ? "And the wood stands." : `You got to floor ${now.floor} of ${now.floors}.` }), b))];
}

function draw() {
  const { phase, fight } = now, season = fight?.season ?? book.seasons[Math.floor((now.floor / now.floors) * 3.99)];
  document.body.dataset.season = season; document.body.dataset.phase = phase; document.body.classList.toggle("night", Boolean(fight?.night));
  const over = phase === "won" || phase === "lost";
  $("self").replaceChildren(...(over ? [] : [!fight && barkBar(now.bark, now.max_bark), el("span", { className: "purse", title: "Acorns" }, art(sign("acorn")), String(now.acorns)), el("span", { textContent: now.floor ? `Floor ${now.floor} of ${now.floors}` : "At the edge of the wood" })].filter(Boolean)));
  $("charms").replaceChildren(...now.charms.map((key) => el("li", { title: `${book.charms[key].name}: ${book.charms[key].words}` }, art(sign(key)), el("span", { textContent: book.charms[key].name }))));
  $("main").replaceChildren(...(over ? endScene() : fight ? fightScene() : phase === "map" ? mapScene() : offerScene()));
  if (!over && !fight) $("main").firstChild.append(el("div", { className: "ground" }, art(wood(season, false), "wood"), art(body("walker"), "body")));
  if (fight) {
    // Turn the wheel the short way on, never back.
    const want = -book.seasons.indexOf(season) * 90; let next = turned;
    while (((next - want) % 360) !== 0) next -= 90;
    const ring = at("#turning"); ring.style.transition = "none"; ring.style.transform = `rotate(${turned}deg)`; void ring.getBoundingClientRect();
    ring.style.transition = ""; ring.style.transform = `rotate(${next}deg)`; turned = next;
  }
}

function keys(e) {
  if (watching || e.ctrlKey || e.metaKey || e.altKey || $("book").open) return;
  if (e.key === "Escape" && chosen) { chosen = null; mark(); return; }
  if (!now.fight) { if (/^[1-9]$/.test(e.key)) pick(now.options[e.key - 1]); return; }
  if (e.key === "e") pick(optionsFor((o) => o.does === "end")[0]);
  else if (/^[1-9]$/.test(e.key)) { if (chosen) aim(now.fight.foes[e.key - 1]?.place); else { const c = document.querySelectorAll(".hand .card")[e.key - 1]; if (c?.matches("button")) choose(c.dataset.card); else if (c) tell("Not enough sap"); } }
}
