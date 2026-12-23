"use strict";
// Two lines through one fight. Each plays in a frame of its own with the game's usual page, which does what this one says.

const told = JSON.parse(document.getElementById("told").textContent), place = (id) => document.getElementById(id);
const make = (tag, props = {}, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children.filter(Boolean)); return node; };

class Lane {
  constructor(fight, who, title, ending) {
    this.line = fight[who]; this.at = 0;
    this.plays = make("ol");
    this.box = make("section", {}, make("h2", { textContent: title }));
    if (!this.line) { this.box.append(make("div", { className: "stage none", textContent: "No line that can be shown." })); this.ready = Promise.resolve(); return; }
    this.frame = make("iframe", { title, tabIndex: -1 });
    const stage = make("div", { className: "stage" }, this.frame);
    this.box.append(stage, this.plays, ending);
    this.ready = new Promise((done) => { this.isReady = done; });
    this.hear = ({ source, data }) => {
      if (source !== this.frame.contentWindow) return;
      if (data.ready) this.isReady();
      if (data.at !== undefined) { this.at = data.at; this.mark(); }
      if (data.done) { this.waiting?.(); this.waiting = null; }
    };
    addEventListener("message", this.hear);
    this.watch = new ResizeObserver(() => { this.frame.style.transform = `scale(${stage.clientWidth / 900})`; }); this.watch.observe(stage);
    this.plays.append(...this.line.map((play, n) => { const b = make("button", { type: "button", textContent: play }); b.addEventListener("click", () => { stop(); this.go(n); }); return make("li", {}, b); }));
    this.frame.srcdoc = new TextDecoder().decode(Uint8Array.from(atob(place(`${who}-${fight.id}`).textContent), (c) => c.charCodeAt(0)));
  }
  mark() { [...this.plays.children].forEach((li, n) => { li.firstChild.className = n < this.at ? "done" : n === this.at ? "now" : ""; }); }
  tell(what) { this.frame?.contentWindow?.postMessage(what, "*"); }
  go(n) { if (this.line) this.tell({ stop: true, go: Math.max(0, Math.min(this.line.length, n)) }); }
  end() { return !this.line || this.at >= this.line.length; }
  walk() { return this.end() ? Promise.resolve() : new Promise((done) => { this.waiting = done; this.tell({ to: this.line.length, speed: 1 }); }); }
  close() { removeEventListener("message", this.hear); this.watch?.disconnect(); }
}

let lanes = [], now = -1, turn = 0, playing = false;
const stop = () => { turn++; playing = false; place("play").textContent = "Play"; for (const lane of lanes) lane.tell({ stop: true }); };

function choose(n) {
  stop(); for (const lane of lanes) lane.close();
  now = n; const fight = told.fights[n];
  [...place("fights").children].forEach((button, k) => button.setAttribute("aria-pressed", String(k === n)));
  place("about").textContent = `Against ${fight.foes.join(" and ")}, in at most ${fight.turns} turns, with ${fight.bark} bark at the start.`;
  const ending = make("p", { className: fight.right ? "yes" : "no", textContent: `The grader: ${fight.detail}.` });
  lanes = [new Lane(fight, "given", "The line of the attempt", ending), new Lane(fight, "best", "A best line", make("p", { textContent: `Won with ${fight.most} bark, the most possible.` }))];
  if (!fight.given) lanes[0].box.append(ending);
  place("lanes").replaceChildren(...lanes.map((lane) => lane.box));
  return Promise.all(lanes.map((lane) => lane.ready)).then(() => { for (const lane of lanes) lane.go(0); });
}

place("result").textContent = `${told.passed ? "Passed" : "Not passed"}. ${told.note}`; place("result").className = told.passed ? "yes" : "no";
place("fights").replaceChildren(...told.fights.map((fight, n) => { const b = make("button", { type: "button" }, make("span", { className: fight.right ? "yes" : "no", textContent: fight.right ? "✓ " : "✗ " }), `Fight ${fight.id}`, make("small", { textContent: fight.foes.join(", ") })); b.addEventListener("click", () => choose(n)); return b; }));
place("play").addEventListener("click", async () => {
  if (playing) return stop();
  if (lanes.every((lane) => lane.end())) for (const lane of lanes) lane.go(0), (lane.at = 0);
  const mine = ++turn; playing = true; place("play").textContent = "Pause";
  await Promise.all(lanes.map((lane) => lane.walk()));
  if (mine === turn) stop();
});
for (const [id, by] of [["back", -1], ["next", 1]]) place(id).addEventListener("click", () => { stop(); for (const lane of lanes) lane.go(lane.at + by); });
choose(Math.max(0, told.fights.findIndex((fight) => !fight.right))).then(() => { document.documentElement.dataset.ready = "yes"; });
