"use strict";
// Plays a recorded walk (`wickerwood-walk/1`): a list of views, and the number of the pick that leads to the next.

async function unpackWalk(text) {
  const raw = Uint8Array.from(atob(text.trim()), (c) => c.charCodeAt(0));
  const plain = new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"));
  return JSON.parse(await new Response(plain).text());
}

// Inside `learn.js`, the page around this one has the controls. It says {go: pick}, {to: pick, speed} or {stop}, and hears
// after each change where the walk is. `done` means that the pick asked for has been reached.
function obey(walk) {
  let goal = null;
  const tell = (more = {}) => parent.postMessage({ at: walk.at, floor: now.floor, bark: now.bark, words: walk.option()?.words ?? "", ...more }, "*");
  const say = walk.say.bind(walk);
  walk.say = () => { say(); tell(); };
  addEventListener("message", async ({ source, data }) => {
    if (source !== parent) return;
    const mine = {}; goal = mine;
    if (data.stop) walk.running = false;
    if (data.go !== undefined) walk.go(data.go);
    if (data.to === undefined) return;
    walk.speed = data.speed;
    // A pick that was stopped half way starts again from its beginning.
    if (walk.at < data.to) walk.go(walk.at);
    while (goal === mine && walk.at < data.to && (await walk.forward()));
    if (goal === mine) tell({ done: true });
  });
  parent.postMessage({ ready: true }, "*");
}

// How long a pick is held up to be read, in milliseconds, before it happens.
const LOOK = { play: 520, end: 420, go: 800, take: 1300, buy: 1300, skip: 1000, heal: 1000, graft: 1200, prune: 1200, choose_graft: 700, choose_prune: 700, leave: 700 };
const pause = (ms) => new Promise((done) => setTimeout(done, ms));

class Walk {
  constructor({ views, picks }, note) {
    Object.assign(this, { views, picks, at: 0, running: false, speed: 1, turn: 0 });
    const button = (id, text, run, label) => { const b = el("button", { id, type: "button", textContent: text, ariaLabel: label ?? text }); b.addEventListener("click", run); return b; };
    this.scrub = el("input", { id: "scrub", type: "range", min: 0, max: picks.length, value: 0, ariaLabel: "Position in the walk" });
    this.scrub.addEventListener("input", () => { this.stop(); this.go(Number(this.scrub.value)); });
    this.toggle = button("play", "Play", () => (this.running ? this.stop() : this.play()));
    this.told = el("p", { id: "told" });
    document.body.append(el("nav", { id: "reel", ariaLabel: "The recorded walk" }, this.told,
      el("div", {}, this.toggle, button("back", "◀", () => { this.stop(); this.go(this.at - 1); }, "One pick back"), button("next", "▶", () => { this.stop(); this.forward(); }, "One pick on"), this.scrub,
        button("pace", "1×", () => { this.speed = { 1: 2, 2: 4, 4: 1 }[this.speed]; $("pace").textContent = `${this.speed}×`; }, "Speed")),
      el("small", { textContent: note || "It is not stated who played." })));
    document.body.classList.add("watching");
    addEventListener("keydown", (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey || $("book").open || e.target === this.scrub || (e.key === " " && e.target instanceof HTMLButtonElement)) return;
      const run = { " ": () => this.toggle.click(), ArrowRight: () => $("next").click(), ArrowLeft: () => $("back").click() }[e.key];
      if (run) { e.preventDefault(); run(); }
    });
  }

  option(i = this.at) { return this.views[i].options[this.picks[i] - 1]; }

  // Straight to a position. Whatever was still moving belongs to the past.
  go(i) {
    this.turn++; busy = false;
    this.at = Math.max(0, Math.min(this.picks.length, i));
    now = this.views[this.at]; draw(); this.say();
  }
  say() {
    this.scrub.value = this.at; this.scrub.style.setProperty("--done", `${(this.at / Math.max(1, this.picks.length)) * 100}%`);
    const option = this.option();
    this.told.replaceChildren(el("b", { textContent: `${this.at} of ${this.picks.length}` }), option ? ` ${option.words}` : now.phase === "won" ? " The walk is won." : now.phase === "lost" ? " The walk is lost." : " The recording ends here.");
  }

  async play(from = null) {
    if (from !== null || this.at >= this.picks.length) this.go(from ?? 0);
    this.running = true; this.toggle.textContent = "Pause";
    while (this.running && (await this.forward()) && this.at < this.picks.length);
    if (this.at >= this.picks.length) this.stop();
  }
  stop() { this.running = false; this.toggle.textContent = "Play"; }

  // One pick: hold it up, let it happen, show what came of it. False if somebody jumped elsewhere meanwhile.
  async forward() {
    if (busy || this.at >= this.picks.length) return false;
    const mine = ++this.turn, option = this.option(), before = now, after = this.views[this.at + 1];
    busy = true;
    this.hold(option);
    await pause((LOOK[option.does] ?? 800) / this.speed);
    if (mine !== this.turn) return false;
    await act(option, before, after);
    if (mine !== this.turn) return false;
    this.at++; now = after; draw(); settle(before, after); this.say();
    busy = false;
    if (option.does === "end") await pause(650 / this.speed);
    return mine === this.turn;
  }
  hold(option) {
    const marks = option.does === "play" ? [[...document.querySelectorAll(".hand .card")].find((c) => c.dataset.card === option.card), option.foe !== null && at(`.foe[data-place="${option.foe}"]`)] : option.does === "end" ? [at(".tray .main")] : document.querySelectorAll(`[data-number="${option.number}"]`);
    for (const e of marks) if (e) { e.classList.add("held"); if (e.closest(".sheet")) e.scrollIntoView({ block: "nearest", inline: "nearest" }); }
  }
}
