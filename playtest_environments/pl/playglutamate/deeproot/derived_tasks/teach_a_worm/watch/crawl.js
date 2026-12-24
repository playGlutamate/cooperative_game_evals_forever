"use strict";
// The first worm of a training beside the best one so far, in the same life. The server lives the lives, and tells the scores.

const $ = (id) => document.getElementById(id), calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const FIRST_LIFE = 4242, PACE = 22, WANTED = 1.2, ASK = 700, QUIET = 60; // a life chosen before any worm had lived it; steps a second; what the task asks for; milliseconds; seconds
const NS = "http://www.w3.org/2000/svg";
const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const shape = (tag, attributes, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v); e.append(...kids); return e; };
const spent = (s) => (s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`);
const several = (n, word) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;

const page = window.worms = { rounds: [], seed: FIRST_LIFE, at: 0, playing: !calm, time: 0, burrows: [new Worm.Burrow($("first")), new Worm.Burrow($("best"))] };
const best = () => page.rounds.reduce((a, b) => (b.score > a.score || !a.round ? b : a));
const ate = (n) => (n ? several(n, "bite") : "nothing yet");

async function live(seed, from = 0) {
  if (page.loading || !page.rounds.length) return;
  page.loading = true;
  try {
    const { round } = best(), answer = await fetch(`/lives?seed=${seed}&round=${round}`), told = await answer.json();
    if (!answer.ok) throw new Error(told.error);
    Object.assign(page, { seed, shown: round, lives: told.worms, at: from });
    told.worms.forEach((life, n) => page.burrows[n].show(life));
    $("best-name").textContent = page.file ? "Your worm" : round ? `The best worm so far, of round ${round}` : "The best worm so far: this one, too";
    $("same").textContent = `Life ${seed}, the same for both: where they lie, the first fruit, and the joint that does not work. ${Worm.sick(told.worms[0])}.`;
    draw(0);
  } catch (error) { console.error(error); } finally { page.loading = false; }
}

function draw(dt) {
  if (!page.lives) return;
  page.burrows.forEach((burrow, n) => {
    const { eaten } = burrow.draw(page.at, dt, calm ? 0 : page.time), note = $(n ? "best-note" : "first-note"), one = n ? page.rounds.find((r) => r.round === page.shown) : page.rounds[0];
    const text = `In this life: ${ate(eaten)}. On average, in checks: ${one.score.toFixed(2)}`; if (note.textContent !== text) note.textContent = text;
  });
  $("bar").value = Math.floor(page.at); $("play").textContent = page.playing ? "Pause" : "Play";
}

function chart() {
  const { rounds, start } = page, box = $("chart"), wide = box.clientWidth, high = box.clientHeight, left = 30, right = 14, top = 30, bottom = 22;
  if (!rounds.length || !wide || page.file) return;
  const most = Math.max(start.rounds, rounds.at(-1).round), full = Math.max(1.5, ...rounds.map((r) => r.score)), x = (n) => left + (n / most) * (wide - left - right), y = (v) => high - bottom - (v / full) * (high - top - bottom), last = rounds.at(-1);
  const svg = shape("svg", { width: wide, height: high, role: "img", "aria-label": `Bites in a life after each round: ${rounds.map((r) => r.score.toFixed(2)).join(", ")}` });
  for (const v of [0, 0.5, 1]) svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(v), y2: y(v) }), shape("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end" }, String(v)));
  svg.append(shape("line", { class: "asked", x1: left, x2: wide - right, y1: y(WANTED), y2: y(WANTED) }), shape("text", { class: "gold", x: left + 4, y: y(WANTED) - 6 }, `${WANTED}: what the task asks for`));
  svg.append(shape("polyline", { class: "line", points: rounds.map((r) => `${x(r.round)},${y(r.score)}`).join(" ") }));
  for (const r of rounds) svg.append(shape("circle", { cx: x(r.round), cy: y(r.score), r: r === best() ? 7 : 4, fill: r.round ? "#1fa37a" : "#8f86e0", stroke: "#fff7ec", "stroke-width": r === best() ? 2 : 0 }));
  // Under the curve there is always room: it climbs.
  const at = x(last.round), end = at > wide - 70; svg.append(shape("text", { class: "big", x: end ? at : at + 8, y: Math.min(high - bottom - 8, y(last.score) + 34), "text-anchor": end ? "end" : "start" }, last.score.toFixed(2)));
  svg.append(shape("text", { x: left, y: high - 4 }, "First worm"), shape("text", { x: wide - right, y: high - 4, "text-anchor": "end" }, `Round ${most}`));
  box.replaceChildren(svg);
}

function mind() {
  const { numbers } = best(), canvas = $("numbers"), rows = 4, wide = 28, g = canvas.getContext("2d"), full = Math.max(...numbers.map(Math.abs)) || 1;
  canvas.width = wide * 12; canvas.height = rows * 12;
  numbers.forEach((n, k) => { const strong = 0.1 + 0.9 * Math.sqrt(Math.abs(n) / full); g.fillStyle = n > 0 ? `rgba(255,207,112,${strong})` : `rgba(96,150,255,${strong})`; g.fillRect((k % wide) * 12, Math.floor(k / wide) * 12, 11, 11); });
}

function words(age, gone) {
  const { start, rounds, test, stopped, file } = page, last = rounds.at(-1);
  if (!start || !last) return;
  $("title").textContent = file ? `The worm of ${file}` : test ? `It takes ${test.score.toFixed(2)} bites on ${test.lives.toLocaleString("en")} new lives` : stopped ? `Stopped after round ${last.round}` : last.round < start.rounds ? `A worm learns to crawl: round ${last.round + 1} of ${start.rounds}` : "The last test, on new lives";
  $("state").textContent = file ? "" : `${test ? "Finished" : stopped ? "Stopped" : gone ? "The trainer has stopped" : age > QUIET ? "No news for a while" : "Training now"}, ${spent((test ?? last).seconds)}, ${several(last.lives, "life").replace("lifes", "lives")} lived`;
  $("learning").hidden = Boolean(file); const [from, to] = start.checks;
  $("curve-note").textContent = `After each round the worm lives the same ${to - from + 1} check lives, which training never uses.${test ? ` The best one then lived ${test.lives.toLocaleString("en")} new lives and took ${test.score.toFixed(2)} bites. ${test.score >= WANTED ? `That reaches the task's mark of ${WANTED}. The task itself` : `The task's mark is ${WANTED}, and the task`} counts other, hidden lives.` : ""}`;
  $("curve-title").textContent = `Bites in a life, on ${to - from + 1} practice checks`;
  const further = $("further"), command = file ? "uv run python -m core.cli train teach_a_worm" : page.further;
  further.hidden = !command;
  if (!further.hidden && further.dataset.command !== command) { further.dataset.command = command; further.replaceChildren(make("p", { textContent: file ? "To train a worm of your own in about a minute, and watch it:" : stopped ? "To go on from the last finished round:" : "To train it further, press Ctrl+C in the terminal and run:" }), make("code", { textContent: command })); }
}

function take(news) {
  if (news.from === 0 && page.run && page.run !== news.run) { location.reload(); return; }
  Object.assign(page, { run: news.run, next: news.next, file: news.file });
  for (const line of news.lines) {
    if (line.kind === "start") Object.assign(page, { start: line, rounds: [], test: null });
    if (line.kind === "round") { page.rounds.push(line); page.test = null; }
    if (line.kind === "test") page.test = line;
    page.stopped = line.kind === "stop"; page.further = line.further;
  }
  // Somebody trains further: the test is not the last word any more.
  if (page.test && page.rounds.at(-1).round < page.start.rounds) page.test = null;
  if (!news.lines.length || !page.rounds.length) return;
  chart(); mind();
  // A better worm takes over at the step where the old one is, unless its life is almost over.
  if (!page.lives || (page.shown !== best().round && page.at < 330)) live(page.seed, page.at);
}

async function follow() {
  for (;;) {
    try { const answer = await fetch(`/news?after=${page.next ?? 0}&run=${page.run ?? ""}`), news = await answer.json(); if (!answer.ok) throw new Error(news.error); take(news); words(news.age, false); } catch (error) { if (!(error instanceof TypeError)) throw error; words(0, true); }
    await new Promise((done) => setTimeout(done, ASK));
  }
}

if (Clip.possible) {
  $("clip").hidden = false;
  $("clip").addEventListener("click", async () => {
    if (!page.lives) return;
    const one = page.rounds.find((r) => r.round === page.shown), button = $("clip"); button.disabled = true;
    const video = await Clip.record({ lives: page.lives, title: page.file ? "Two worms in the same life" : one.round ? `The first worm, and one after ${spent(one.seconds)} of training` : "The first worm", names: ["The first worm", page.file ? "This worm" : `After round ${one.round}`], tell: (done) => { button.textContent = `Recording ${Math.round(done * 100)}%`; } });
    button.disabled = false; button.textContent = "Save clip"; Clip.save(video, `worm-in-life-${page.seed}`);
  });
}
$("play").addEventListener("click", () => { page.playing = !page.playing; if (page.playing && page.at >= 399) page.at = 0; draw(0); });
$("other").addEventListener("click", () => live(page.seed + 1));
$("bar").addEventListener("input", () => { page.playing = false; page.at = Number($("bar").value); page.burrows.forEach((b) => { b.eye = null; }); draw(0); });
new ResizeObserver(() => { chart(); draw(0); }).observe(document.querySelector("main"));
let before = performance.now();
const tick = (now) => {
  requestAnimationFrame(tick);
  const dt = Math.min(0.1, (now - before) / 1000); if (now - before < 24) return; before = now;
  if (!page.playing || !page.lives || document.hidden) return;
  page.time += dt; page.at += dt * PACE;
  if (page.at >= 399 + PACE) { page.at = 399; live(page.seed + 1); } // a moment to look at the end, then the next life
  draw(dt);
};
if (!new URLSearchParams(location.search).has("still")) requestAnimationFrame(tick);
follow().catch((error) => { $("state").textContent = error.message; console.error(error); });
