"use strict";
// Shows a training while it goes on: every walk of a round as a thread up the wood, and the cards that the walker takes, as
// they change places on their shelf. All of it is read from the trainer's file. Words reach the page as text only.

const book = JSON.parse($("book").textContent), FLOORS = 20;
const share = (a, b) => (b ? Math.round((a / b) * 100) : 0);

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

const climb = new Climb($("wood"), { floors: FLOORS, shown: () => shown()?.walks });
const fate = (walk) => (walk.by ? `fell on floor ${walk.lanes.length} to the ${book.foes[walk.by].replace(/^The /, "")}` : "beat the Feller");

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
    const young = news.age <= 60 && !news.lines.some((l) => l.kind === "round" && l.seconds > 20);
    if (fresh && !young) for (const line of news.lines) hear(line, false); else waiting.push(...news.lines);
    Object.assign(told, { run: news.run, next: news.next, age: news.age });
    if (!waiting.length || news.age > 60) draw();
    tellOn();
    if (told.test || told.stop) pause = 2000;
  } catch (error) { $("alert").textContent = error instanceof TypeError ? "The training has stopped answering. Is it still running?" : error.message; pause = 2000; }
  setTimeout(listen, pause);
}

$("patterns").innerHTML = patterns(); $("title").innerHTML = title();
$("cards").append(...[...cards.values()].map(({ e }) => e)); $("foes").append(...[...foes.values()].map(({ e }) => e));
climb.size(); draw();
new ResizeObserver(() => { climb.size(); shelve(); }).observe($("wood"));
listen();
