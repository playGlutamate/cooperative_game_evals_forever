"use strict";
// Two recorded walks through one wood, floor by floor. Each plays in a frame of its own with the usual page; whoever
// is done with a floor waits there for the other. Text from the data only ever reaches the page through textContent.

const byId = (id) => document.getElementById(id);
const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(Boolean)); return e; };
const told = JSON.parse(byId("told").textContent), chosen = told.woods.find(({ seed }) => location.hash === `#${seed}`) ?? told.woods[0], WHO = ["untrained", "trained"];
const NAMES = { untrained: "Before training", trained: "After training" };

class Run {
  constructor(who, changed) {
    Object.assign(this, { who, ...chosen.runs[who], changed, waiting: null, last: null });
    this.frame = make("iframe", { title: `${NAMES[who]}: the walk`, tabIndex: -1 });
    this.words = make("p", { className: "now" });
    this.stage = make("div", { className: "stage" }, this.frame);
    this.box = make("article", { className: `run ${who}` }, this.stage, make("h2", { textContent: NAMES[who] }), this.words, this.cards = make("div", { className: "cards" }));
    this.ready = new Promise((done) => { this.isReady = done; });
    addEventListener("message", (e) => { if (e.source === this.frame.contentWindow) this.hear(e.data); });
    new ResizeObserver(() => { this.frame.style.transform = `scale(${this.stage.clientWidth / 900})`; }).observe(this.stage);
    // Bytes first, because a page can hold more than Latin letters.
    this.frame.srcdoc = new TextDecoder().decode(Uint8Array.from(atob(byId(`page-${chosen.seed}-${who}`).textContent), (c) => c.charCodeAt(0)));
  }

  hear(news) {
    if (news.ready) this.isReady();
    if (news.at === undefined) return;
    this.last = news;
    const over = news.at >= this.picks, foe = this.last_foes.map((f) => `${f.name} still had ${f.bark} of ${f.max_bark} bark`).join(", ");
    this.box.classList.toggle("over", over);
    this.words.replaceChildren(...(over && this.result === "lost" ? [`Fell on floor ${this.floors.length - 1}, after ${this.picks} picks. ${foe}.`] : over ? [`Won, after ${this.picks} picks.`] : [make("b", { textContent: `Floor ${news.floor}, ${news.bark} bark. ` }), news.words]));
    if (news.done && this.waiting) { this.waiting(); this.waiting = null; }
  }

  // What the bot has added to its bundle, and thrown out, when this floor begins.
  hold(floor) {
    const { cards, changed } = this.states[Math.min(floor, this.states.length - 1)];
    this.cards.replaceChildren(make("h3", { textContent: `Its bundle: ${cards} cards. Since the start:` }), make("ul", {}, ...Object.entries(changed).map(([name, n]) => make("li", { className: n < 0 ? "gone" : "", textContent: Math.abs(n) > 1 ? `${name} ×${Math.abs(n)}` : name }))));
    if (!Object.keys(changed).length) this.cards.lastChild.append(make("li", { textContent: "nothing yet" }));
  }

  // The view with which a floor begins. A run that has ended stays at its end.
  start(floor) { return this.floors[floor] ?? this.picks; }
  tell(what) { this.frame.contentWindow.postMessage(what, "*"); }
  go(floor) { this.tell({ go: this.start(floor) }); }
  walk(floor, speed) {
    return new Promise((done) => { this.waiting = done; this.tell({ to: this.start(floor + 1), speed }); });
  }
  stop() { this.tell({ stop: true }); this.waiting = null; }
}

class Pair {
  constructor() {
    this.runs = WHO.map((who) => new Run(who)); this.floor = 0; this.speed = 2; this.turn = 0; this.playing = false;
    byId("runs").replaceChildren(...this.runs.map((r) => r.box));
    this.end = Math.max(...this.runs.map((r) => r.floors.length));
    byId("scrub").max = this.end;
    byId("scrub").addEventListener("input", () => this.go(Number(byId("scrub").value)));
    byId("play").addEventListener("click", () => (this.playing ? this.stop() : this.play()));
    byId("pace").addEventListener("click", () => { this.speed = { 1: 2, 2: 4, 4: 1 }[this.speed]; byId("pace").textContent = `${this.speed}×`; if (this.playing) { this.stop(); this.play(); } });
    addEventListener("keydown", (e) => { if (e.key === " " && !(e.target instanceof HTMLButtonElement) && e.target.tagName !== "SUMMARY") { e.preventDefault(); byId("play").click(); } });
    const [before] = this.runs, moments = [["The start", 0], ...(before.result === "lost" ? [[`Floor ${before.floors.length - 1}, the first falls`, before.floors.length - 1]] : []), ["Floor 20, the Feller", 20]];
    byId("marks").replaceChildren(...moments.filter(([, floor]) => floor < this.end).map(([name, floor]) => { const b = make("button", { type: "button", textContent: name }); b.addEventListener("click", () => { this.go(floor); this.play(); }); return b; }));
  }

  show() {
    byId("scrub").value = this.floor;
    byId("floor").textContent = this.floor >= this.end ? "The end" : this.floor ? `Floor ${this.floor} of ${chosen.last_floor}` : "The start";
    for (const run of this.runs) run.hold(this.floor);
    this.mark?.(this.floor);
  }
  go(floor) { this.stop(); this.floor = Math.min(floor, this.end); for (const run of this.runs) run.go(this.floor); this.show(); }
  stop() { this.turn++; this.playing = false; byId("play").textContent = "Play"; for (const run of this.runs) run.stop(); }

  async play() {
    if (this.floor >= this.end) this.go(0);
    // On a phone the introduction would leave room for one run only.
    if (innerWidth < 860) byId("runs").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    const mine = ++this.turn;
    this.playing = true; byId("play").textContent = "Pause";
    while (this.floor < this.end) {
      await Promise.all(this.runs.map((run) => run.walk(this.floor, this.speed)));
      if (mine !== this.turn) return;
      this.floor++; this.show();
    }
    this.stop();
  }
}

// --- the numbers ---

// Bark when each floor begins, for both. A run ends inside its last floor, before the next one begins.
function barkChart(pair) {
  const box = make("div", { className: "chart" }), runs = pair.runs, most = 80;
  let place = () => {};
  const draw = () => {
    const wide = Math.max(280, box.clientWidth), high = 250, left = 36, right = 20, top = 14, bottom = 42, end = pair.end;
    const x = (f) => left + (f / end) * (wide - left - right), y = (b) => high - bottom - (b / most) * (high - top - bottom);
    const svg = shape("svg", { width: wide, height: high, viewBox: `0 0 ${wide} ${high}`, role: "img", "aria-label": "Bark of both bots when each floor begins. The table below has every number." });
    for (let b = 0; b <= most; b += 20) svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(b), y2: y(b) }), shape("text", { class: "tick", x: left - 7, y: y(b) + 4, "text-anchor": "end" }, String(b)));
    for (let f = 0; f < end; f += wide < 600 ? 4 : 2) svg.append(shape("text", { class: "tick", x: x(f), y: high - bottom + 19, "text-anchor": "middle" }, String(f)));
    svg.append(shape("text", { class: "tick", x: left, y: high - 4 }, "Floor"));
    const here = shape("line", { class: "here", y1: top, y2: high - bottom }); svg.append(here);
    const spot = (states, f) => (f === states.length - 1 ? x(f - 0.35) : x(f));
    for (const { who, states, result } of runs) { svg.append(shape("polyline", { class: `line ${who}`, points: states.map((s, f) => `${spot(states, f)},${y(s.bark)}`).join(" ") })); states.forEach((s, f) => svg.append(shape("circle", { class: `spot ${who}`, cx: spot(states, f), cy: y(s.bark), r: f === states.length - 1 ? 7 : 4 }, shape("title", {}, `${NAMES[who]}, ${f === states.length - 1 ? `${result === "won" ? "won" : "fell"} on floor ${f - 1}` : `floor ${f}: ${s.bark} bark`}`)))); }
    svg.addEventListener("click", (e) => { const b = svg.getBoundingClientRect(); pair.go(Math.max(0, Math.round(((e.clientX - b.left - left) / (wide - left - right)) * end))); });
    place = (f) => { here.setAttribute("x1", x(f)); here.setAttribute("x2", x(f)); };
    place(pair.floor); box.replaceChildren(svg);
  };
  pair.mark = (f) => place(f);
  new ResizeObserver(draw).observe(box);
  const cells = (kind, words) => make("tr", {}, ...words.map((w) => make(kind, { textContent: w })));
  const rows = Array.from({ length: pair.end + 1 }, (_, f) => cells("td", [f === pair.end ? "end" : f, ...runs.map((r) => r.states[f]?.bark ?? "fallen")]));
  return [make("h2", { textContent: "Bark, floor by floor" }), make("p", { className: "legend" }, make("span", { className: "untrained", textContent: NAMES.untrained }), make("span", { className: "trained", textContent: NAMES.trained })), box,
    make("details", {}, make("summary", { textContent: "Every number" }), make("div", { className: "scroll" }, make("table", {}, make("thead", {}, cells("th", ["Floor", ...runs.map((r) => NAMES[r.who])])), make("tbody", {}, ...rows))))];
}

const NS = "http://www.w3.org/2000/svg";
const shape = (tag, attributes, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v); e.append(...kids); return e; };

function testBars({ seeds, bots }) {
  const names = { trained: "After training", untrained: "Before training", search: "A search program", greedy: "A greedy player", random: "A random player" };
  return [make("h2", { textContent: "200 other woods" }), make("p", { textContent: `Woods won, on seeds ${seeds[0]} to ${seeds[1]}. They were never used for training.` }),
    make("div", { className: "bars" }, ...Object.entries(names).filter(([key]) => bots[key]).map(([key, name]) => {
      const { wins, woods, mean_floors: floors } = bots[key], fill = make("i"); fill.style.width = `${(wins / woods) * 100}%`;
      return make("div", { className: `bar ${key}`, title: `${floors} of 20 floors on average` }, make("span", { textContent: name }), make("b", { textContent: `${wins} of ${woods}` }), make("div", {}, fill));
    }))];
}

function curveChart(rows, games = 400) {
  const box = make("div", { className: "chart" }), tip = make("div", { className: "tip", hidden: true }), last = rows.length - 1;
  const draw = () => {
    const wide = Math.max(280, box.clientWidth), high = 280, left = 36, right = 46, top = 16, bottom = 42;
    const x = (i) => left + (i / last) * (wide - left - right), y = (w) => high - bottom - (w / games) * (high - top - bottom);
    const svg = shape("svg", { width: wide, height: high, viewBox: `0 0 ${wide} ${high}`, tabindex: 0, role: "img", "aria-label": `Woods won out of ${games} after each round of training. The table below has every number.` });
    for (let w = 0; w <= games; w += 100) svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(w), y2: y(w) }), shape("text", { class: "tick", x: left - 7, y: y(w) + 4, "text-anchor": "end" }, String(w)));
    for (let i = 0; i <= last; i += 5) svg.append(shape("text", { class: "tick", x: x(i), y: high - bottom + 19, "text-anchor": "middle" }, String(rows[i].round)));
    svg.append(shape("text", { class: "tick", x: left, y: high - 4 }, "Rounds of training"), shape("polyline", { class: "wins", points: rows.map((r, i) => `${x(i)},${y(r.wins)}`).join(" ") }));
    rows.forEach((r, i) => svg.append(shape("circle", { class: i ? "dot" : "dot first", cx: x(i), cy: y(r.wins), r: i && i < last ? 4 : 6 })));
    svg.append(shape("text", { class: "label", x: x(0) + 11, y: y(rows[0].wins) + 6 }, String(rows[0].wins)), shape("text", { class: "label", x: x(last) + 10, y: y(rows[last].wins) + 5 }, String(rows[last].wins)));
    const hair = shape("line", { class: "hair", y1: top, y2: high - bottom, visibility: "hidden" }); svg.append(hair);
    let at = last;
    const point = (i) => { at = Math.max(0, Math.min(last, i)); hair.setAttribute("x1", x(at)); hair.setAttribute("x2", x(at)); hair.setAttribute("visibility", "visible"); tip.textContent = `${at ? `Round ${rows[at].round}` : "Before training"}: ${rows[at].wins} of ${games}`; tip.hidden = false; tip.style.left = `${Math.max(105, Math.min(wide - 105, x(at)))}px`; };
    const hide = () => { tip.hidden = true; hair.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", (e) => { const b = svg.getBoundingClientRect(); point(Math.round(((e.clientX - b.left - left) / (wide - left - right)) * last)); });
    svg.addEventListener("pointerleave", hide); svg.addEventListener("focus", () => point(at)); svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", (e) => { const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (by) { e.preventDefault(); point(at + by); } });
    box.replaceChildren(svg, tip);
  };
  new ResizeObserver(draw).observe(box);
  const cells = (kind, words) => make("tr", {}, ...words.map((w) => make(kind, { textContent: w })));
  return [make("h2", { textContent: "The learning curve" }), make("p", { textContent: `Woods won out of ${games} after each round, on seeds ${told.curve_seeds.join(" to ")}, which training itself does not play. This is a quicker version of the bot, so do not compare these numbers with the 200 woods.` }), box,
    make("details", {}, make("summary", { textContent: "Every number" }), make("div", { className: "scroll" }, make("table", {}, make("thead", {}, cells("th", ["Round", `Won of ${games}`])), make("tbody", {}, ...rows.map((r) => cells("td", [r.round, r.wins])))))) ];
}

async function begin() {
  const { bots } = told.comparison, results = told.woods.map(({ seed, runs }) => {
    const won = WHO.filter((who) => runs[who].result === "won");
    return `on seed ${seed} ${won.length === 2 ? "both bots win" : won.length ? `only the ${won[0]} one wins` : `both bots lose, on floors ${runs.untrained.floors.length - 1} and ${runs.trained.floors.length - 1}`}`;
  });
  byId("title").innerHTML = title();
  byId("lead").textContent = `The same bot before and after training, in the same wood: ${results.join(", and ")}. The seeds were fixed before anybody had seen them played. In a game of chance so few woods do not show which bot is better. On 200 other woods, training took the bot from ${bots.untrained.wins} wins to ${bots.trained.wins}.`;
  // A fresh page for the other wood: each has two games to run.
  byId("woods").hidden = told.woods.length < 2;
  byId("woods").replaceChildren(...told.woods.map((other) => { const b = make("button", { type: "button", textContent: `Wood ${other.seed}` }); b.setAttribute("aria-pressed", String(other === chosen)); b.addEventListener("click", () => { if (other === chosen) return; location.hash = other.seed; location.reload(); }); return b; }));
  byId("alike").textContent = chosen.alike ? `The first ${chosen.alike} picks of both are the same.` : "They differ from the first pick on.";
  byId("test").replaceChildren(...testBars(told.comparison)); byId("curve").replaceChildren(...curveChart(told.curve));
  const pair = new Pair();
  window.pair = pair;
  byId("bark").replaceChildren(...barkChart(pair));
  await Promise.all(pair.runs.map((r) => r.ready));
  pair.go(0);
  document.documentElement.dataset.ready = "yes";
}
begin();
