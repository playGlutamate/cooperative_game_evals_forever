"use strict";
// Several runs in one world, on one clock: the same step of the game shows in every picture at the same time.
// What is not there yet stays an empty place. Text from the data only ever reaches the page through textContent.

const BOTS = {
  zero: { name: "From zero", what: "The trained bot's own program, with every number that steers the fight at 0." },
  hand: { name: "Hand-written", what: "The same program, with a fight written by hand instead." },
  trained: { name: "Trained", what: "The same program, with the numbers that training found for the fight and the plan." },
};
const NINE = Object.keys(TITLES);
const make = (tag, props = {}, ...kids) => {
  const { data, ...rest } = props, e = Object.assign(document.createElement(tag), rest);
  Object.assign(e.dataset, data); e.append(...kids.filter(Boolean));
  return e;
};

// One film among several. It has a picture and nothing else; the page around it shows the rest.
class Runner extends Player {
  direct() {
    const { clock, film } = this;
    this.timeline = { length: clock.length, at: clock.at, frame: (s) => Math.min(film.count - 1, clock.frame(s)), second: (f) => clock.second(f), rate: (s) => clock.rate(s), shared: [], together: () => false };
    this.director = new Director(film, this.world, this.timeline, this.calm);
  }
  labels() {}
  input() {}
  hud() {}
}

class Race {
  constructor(films, test) {
    this.test = test;
    // The clock slows down for whatever matters in any of the runs.
    const all = Object.values(films), longest = Math.max(...all.map((f) => f.count));
    const events = all.flatMap((f) => [...f.events, ...(f.json.result?.status === "lost" ? [{ kind: "kill", name: "", frame: f.count - 1 }] : [])]);
    this.clock = new Timeline({ count: longest, events, bloomFrame: Math.min(...all.map((f) => f.bloomFrame)), fight: [Infinity, Infinity] }, true);
    this.second = 0; this.speed = 1; this.playing = false; this.turn = 0;
    this.runs = Object.entries(BOTS).map(([key, bot]) => this.#place(key, bot, films[key]));
    $("runs").replaceChildren(...this.runs.map((r) => r.box));
    this.live = this.runs.filter((r) => r.player);
    this.#controls();
    this.#chapters();
    this.#alike();
    this.show();
  }

  #place(key, { name, what }, film) {
    const box = make("article", { className: film ? "run" : "run empty", data: { bot: key } }), head = make("h2", {}, make("i"), name), words = make("p", { textContent: what });
    if (!film) {
      box.append(make("div", { className: "picture" }, make("strong", { textContent: "No film yet" }), make("span", { textContent: "This run has not been made. Nothing stands in for it." })), head, words);
      return { key, box };
    }
    const canvas = make("canvas", { role: "img", ariaLabel: `The ${name.toLowerCase()} bot's run` }), end = make("p", { className: "end", hidden: true });
    const pips = make("ol", { className: "pips", ariaLabel: "Milestones" }, ...NINE.map((m) => make("li", { title: titleOf(m)[0] })));
    const now = make("p", { className: "now" });
    const tally = this.test?.bots[key];
    box.append(...[make("div", { className: "picture" }, canvas, end), head, words, pips, now, tally && make("p", { className: "tally" }, "Last test: ", make("b", { textContent: `${tally.wins} of ${tally.games}` }), " worlds won")].filter(Boolean));
    const player = new Runner(film, { canvas, clock: this.clock });
    player.renderer.setQuality({ ...player.renderer.quality, shadow: 1024, shadowEvery: 2 });
    const { status, steps } = film.json.result, by = film.events.findLast((e) => e.kind === "death")?.name;
    end.append(make("strong", { textContent: status === "won" ? "Won" : status === "lost" ? "Fell" : "Stopped" }), make("span", { textContent: `at step ${steps}${by ? `, to ${{ gnaw: "the Gnaw", husk: "a husk", rootling: "a rootling", fall: "a fall" }[by] ?? by}` : ""}` }));
    return { key, box, player, film, pips, now, end };
  }

  // Up to which step do the bots do exactly the same? Worked out from the films.
  #alike() {
    if (this.live.length < 2) return;
    const [first, ...others] = this.live, name = (r) => BOTS[r.key].name.replace("From", "from").replace("Hand", "hand").replace("Trained", "trained");
    $("alike").textContent = others.map((r) => {
      const a = first.film.frames, b = r.film.frames;
      let f = 0;
      while (f < a.length && f < b.length && JSON.stringify(a[f].player) === JSON.stringify(b[f].player)) f++;
      return `The ${name(r)} bot and the one ${name(first)} play step for step alike until step ${f}.`;
    }).join(" ");
  }

  // Where something begins in the first run that gets there. A run whose fight starts later has its own chapter.
  #chapters() {
    const from = (find) => Math.min(...this.live.map(({ film }) => find(film)).filter((f) => Number.isFinite(f)));
    // The worm wakes far away, so a fight begins with its first charge.
    const begins = (film) => film.events.find((e) => e.kind === "boss" && e.name === "charge")?.frame ?? film.fight[0];
    const fight = from(begins);
    const list = [
      ["First night", from((film) => film.events.find((e) => e.kind === "dusk")?.frame)],
      [titleOf("rootworld")[0], from((film) => film.milestones.find((m) => m.name === "rootworld")?.frame)],
      ["Skip to the fight", fight],
      ...this.live.filter(({ film }) => begins(film) > fight + 60 && begins(film) < Infinity).map(({ key, film }) => [`${BOTS[key].name} bot's fight`, begins(film)]),
      ["Bloom", from((film) => film.bloomFrame)],
    ].filter(([, frame]) => Number.isFinite(frame)).sort((a, b) => a[1] - b[1]);
    this.chapters = list.map(([name, frame]) => {
      // A moment of run-up, so that the first thing seen is what leads there.
      const second = Math.max(0, this.clock.second(frame) - 0.4), mark = make("i"), button = make("button", { type: "button", className: frame === fight ? "fight" : "" }, `${name} `, make("small", { textContent: `step ${frame}` }));
      mark.style.left = this.#along(this.clock.second(frame));
      button.addEventListener("click", () => { this.seek(second); this.play(true); });
      $("marks").append(mark); $("chapters").append(button);
      return { second, button };
    });
  }

  // The slider's thumb is 18 pixels wide and stays inside the track.
  #along(second) { const part = second / this.clock.length; return `calc(${part * 100}% + ${9 - part * 18}px)`; }

  seek(second) {
    this.second = clamp(second, 0, this.clock.length);
    for (const { player } of this.live) { player.seek(this.second, 1); player.draw(); }
    this.show();
  }

  play(on = !this.playing) {
    if (on && this.second >= this.clock.length) this.seek(0);
    this.playing = on; $("play").textContent = on ? "Pause" : "Play";
  }

  // The words around the pictures.
  show() {
    const frame = Math.floor(this.clock.frame(this.second));
    $("step").textContent = `Step ${frame}`;
    if (document.activeElement !== $("scrub") || this.playing) $("scrub").value = (this.second / this.clock.length) * 1000;
    $("scrub").style.setProperty("--done", this.#along(this.second));
    const here = this.chapters.findLast((c) => this.second >= c.second);
    for (const c of this.chapters) c.button.ariaCurrent = c === here ? "step" : null;
    for (const { film, pips, now, end } of this.live) {
      const reached = film.milestones.filter((m) => m.frame <= frame), last = reached.at(-1), over = frame >= film.count - 1;
      [...pips.children].forEach((li, i) => li.classList.toggle("on", i < reached.length));
      now.textContent = last ? `${titleOf(last.name)[0]}, ${reached.length} of 9` : "0 of 9 milestones";
      end.hidden = !over;
    }
  }

  #controls() {
    const speeds = [1, 2, 4];
    $("play").addEventListener("click", () => this.play());
    $("speed").addEventListener("click", () => { this.speed = speeds[(speeds.indexOf(this.speed) + 1) % speeds.length]; $("speed").textContent = `${this.speed}×`; });
    $("scrub").addEventListener("input", () => this.seek(($("scrub").value / 1000) * this.clock.length));
    addEventListener("keydown", (e) => { if (e.key === " " && !(e.target instanceof HTMLButtonElement)) { e.preventDefault(); this.play(); } });
  }

  // One picture is drawn at a time, so three films cost about as much as one.
  run() {
    let before = performance.now(), spent = 0, counted = 0;
    const tick = (now) => {
      const real = (now - before) / 1000, dt = Math.min(0.25, real); before = now;
      if (this.playing) {
        this.second = Math.min(this.clock.length, this.second + dt * this.speed);
        if (this.second >= this.clock.length) this.play(false);
      }
      for (const { player } of this.live) { player.second = this.second; if (this.playing || !player.calm) player.advance(dt); }
      this.live[this.turn++ % this.live.length].player.draw(dt * this.live.length);
      this.show();
      spent += real; counted++;
      if (counted === 45 || spent > 1.2) {
        if (spent / counted > 0.022 && !options.has("sharp") && !document.hidden) for (const { player: { renderer } } of this.live) renderer.setQuality({ ...renderer.quality, shadowEvery: 4, scale: Math.max(0.45, renderer.quality.scale * 0.75) });
        spent = counted = 0;
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
}

// --- the numbers ---

const NS = "http://www.w3.org/2000/svg";
const shape = (tag, attributes, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v); e.append(...kids); return e; };
const waiting = (text) => make("div", { className: "waiting" }, make("strong", { textContent: "Not measured yet" }), make("span", { textContent: text }));

function curveChart({ rows, hand, seeds, shipped }) {
  // The bot in the film is one of these rounds, and not always the last.
  const kept = shipped === null || shipped === undefined ? rows.length - 1 : rows.findIndex((r) => r.checkpoint === shipped);
  const games = rows[0].games, box = make("div", { className: "chart" }), tip = make("div", { className: "tip", hidden: true });
  const draw = () => {
    const wide = Math.max(280, box.clientWidth), high = 270, left = 34, right = wide < 520 ? 14 : 132, top = 30, bottom = 40, last = rows.length - 1;
    const x = (i) => left + (last ? i / last : 0.5) * (wide - left - right), y = (w) => high - bottom - (w / games) * (high - top - bottom);
    const svg = shape("svg", { width: wide, height: high, viewBox: `0 0 ${wide} ${high}`, tabindex: 0, role: "img", "aria-label": `Games won out of ${games} after each round of training. The table below has every number.` });
    for (let k = 0; k <= 4; k++) { const w = Math.round((games * k) / 4); svg.append(shape("line", { class: "grid", x1: left, x2: wide - right, y1: y(w), y2: y(w) }), shape("text", { class: "tick", x: left - 7, y: y(w) + 4, "text-anchor": "end" }, String(w))); }
    const every = Math.ceil(rows.length / (wide < 520 ? 6 : 12));
    rows.forEach((r, i) => { if (i % every === 0) svg.append(shape("text", { class: "tick", x: x(i), y: high - bottom + 18, "text-anchor": "middle" }, String(r.checkpoint))); });
    svg.append(shape("text", { class: "tick", x: left, y: high - 4 }, "Rounds of training"));
    // Where the first stage, the fight alone, hands over to whole games.
    const swap = rows.findIndex((r) => r.stage === "whole game");
    if (swap > 0) { const at = (x(swap) + x(swap - 1)) / 2; svg.append(shape("line", { class: "swap", x1: at, x2: at, y1: top, y2: high - bottom }), shape("text", { class: "tick", x: at - 6, y: 14, "text-anchor": "end" }, "trains the fight"), at + 86 < wide ? shape("text", { class: "tick", x: at + 6, y: 14 }, "whole games") : ""); }
    const near = hand !== null && Math.abs(y(hand) - y(rows[kept].wins)) < 17;
    if (hand !== null) {
      svg.append(shape("line", { class: "hand", x1: left, x2: wide - right, y1: y(hand), y2: y(hand) }));
      if (wide >= 520) svg.append(shape("text", { class: "label", x: wide - right + 10, y: y(hand) + 4 + (near ? (rows[kept].wins >= hand ? 10 : -10) : 0) }, `Hand-written ${hand}`));
    }
    svg.append(shape("polyline", { class: "trained", points: rows.map((r, i) => `${x(i)},${y(r.wins)}`).join(" ") }));
    rows.forEach((r, i) => svg.append(shape("circle", { class: i === kept ? "dot kept" : i ? "dot" : "dot first", cx: x(i), cy: y(r.wins), r: i === kept ? 7 : 4 })));
    if (wide >= 520) svg.append(shape("text", { class: "label", x: wide - right + 10, y: y(rows[kept].wins) + 4 - (near ? (rows[kept].wins >= hand ? 8 : -8) : 0) }, `Round ${rows[kept].checkpoint}: ${rows[kept].wins}`));
    const hair = shape("line", { class: "hair", y1: top, y2: high - bottom, visibility: "hidden" }); svg.append(hair);
    let at = last;
    const point = (i) => {
      at = clamp(i, 0, last); const r = rows[at];
      hair.setAttribute("x1", x(at)); hair.setAttribute("x2", x(at)); hair.setAttribute("visibility", "visible");
      tip.replaceChildren(make("span", { textContent: at ? `Round ${r.checkpoint}` : "Before training" }), make("b", {}, make("i", { data: { bot: at ? "trained" : "zero" } }), `${r.wins} of ${games} won`), hand !== null && make("b", {}, make("i", { data: { bot: "hand" } }), `${hand} by hand`), make("span", { textContent: `${r.mean_milestones.toFixed(1)} milestones on average` }));
      tip.hidden = false; tip.style.left = `${clamp(x(at), 84, wide - 84)}px`;
    };
    const hide = () => { tip.hidden = true; hair.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", (e) => { const b = svg.getBoundingClientRect(); point(Math.round(((e.clientX - b.left - left) / (wide - left - right)) * last)); });
    svg.addEventListener("pointerleave", hide); svg.addEventListener("focus", () => point(at)); svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", (e) => { const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (by) { e.preventDefault(); point(at + by); } });
    box.replaceChildren(svg, tip);
  };
  const legend = make("p", { className: "legend" }, make("span", {}, make("i", { data: { bot: "trained" } }), "In training"), make("span", {}, make("i", { className: "round", data: { bot: "trained" } }), `Round ${rows[kept].checkpoint}, the bot in the film`), make("span", {}, make("i", { className: "round", data: { bot: "zero" } }), "From zero"), hand !== null && make("span", {}, make("i", { data: { bot: "hand" } }), "Hand-written, on the same worlds"));
  const table = make("details", {}, make("summary", { textContent: "Every number" }), make("div", { className: "scroll" }, make("table", {}, make("thead", {}, make("tr", {}, ...["Round", "Stage", "Won", "Milestones, mean"].map((t) => make("th", { textContent: t })))),
    make("tbody", {}, ...rows.map((r) => make("tr", {}, ...[r.checkpoint, r.stage, `${r.wins} of ${r.games}`, r.mean_milestones].map((t) => make("td", { textContent: t }))))))));
  new ResizeObserver(draw).observe(box);
  return [make("p", { textContent: `Games won out of ${games}, on worlds ${seeds[0]} to ${seeds[1]}. Training never plays them${shipped === null || shipped === undefined ? "." : `, but round ${shipped} was picked by these results. So this is not an untouched test: the last test is.`}` }), legend, box, table];
}

function testBars({ bots, seeds }) {
  return [make("p", { textContent: `Games won in worlds ${seeds[0]} to ${seeds[1]}, which were kept for this last test.` }), make("div", { className: "bars" }, ...Object.entries(BOTS).map(([key, { name }]) => {
    const b = bots[key], row = make("div", { className: "bar", data: { bot: key } }, make("span", { textContent: name }));
    if (!b) { row.append(make("em", { textContent: "not measured yet" })); return row; }
    const fill = make("i"); fill.style.width = `${(b.wins / b.games) * 100}%`;
    row.append(make("div", { title: `${name}: ${b.wins} of ${b.games} won, ${b.mean_milestones} milestones on average` }, fill), make("b", { textContent: `${b.wins} of ${b.games}` }));
    return row;
  }))];
}

async function beginLearning() {
  const { seed, note, curve, test } = JSON.parse($("facts-data").textContent), films = {};
  drawLogo($("logo"));
  $("note").textContent = `Three bots, one world: seed ${seed}. ${note}`;
  for (const key of Object.keys(BOTS)) if ($(`film-${key}`)) films[key] = await unpackFilm($(`film-${key}`).textContent);
  $("numbers").replaceChildren(
    make("article", {}, make("h2", { textContent: "The learning curve" }), ...(curve ? curveChart(curve) : [waiting("The curve appears here when training has finished.")])),
    make("article", {}, make("h2", { textContent: "The last test" }), ...(test ? testBars(test) : [waiting("All three bots will play the same worlds, which nobody has looked at before.")])));
  const race = new Race(films, test);
  window.race = race;
  if (options.has("at")) race.seek(Number(options.get("at"))); else race.seek(0);
  if (!options.has("still")) { race.run(); if (options.has("play")) race.play(true); }
  document.documentElement.dataset.ready = "yes";
}
beginLearning().catch((error) => { $("note").textContent = error.message; console.error(error); });
