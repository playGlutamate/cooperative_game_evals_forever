"use strict";
// Walks as threads up the wood, with a light where each one ends. The page of a training and those of attempts share it, with the
// small helpers that both need. Words reach a page as text only.

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const { html, ...rest } = props, e = Object.assign(document.createElement(tag), rest); if (html) e.innerHTML = html; e.append(...kids.filter(Boolean)); return e; };
const art = (html, className = "") => el("span", { html, className, ariaHidden: "true" }); // only ever pictures from art.js
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const many = (n) => n.toLocaleString("en");

// `box` holds a canvas, a list for the numbers of the floors and a place for the Feller. A walk has its `lanes`, one digit for each
// floor that it entered, `by`, which is empty if it got to the top, and `place`, its number among the walks. `cut` says that it was cut short.
// `first` is how far across the first walk goes, from 0 to 1.
class Climb {
  constructor(box, { floors = 20, shown, first = 0 }) {
    const [canvas, list, lost] = ["canvas", "ol", ".lost"].map((what) => box.querySelector(what));
    Object.assign(this, { box, floors, shown, first, canvas, list, lost, still: document.createElement("canvas"), moving: [], ends: [], running: false });
    box.prepend(art(trees(), "trees")); if (lost) lost.append(art(body("feller")));
  }

  // Where a walk is on a floor. Its own place across is spread evenly, and the three lanes bend it a little.
  at(walk, floor) {
    const spread = (this.first + walk.place * 0.6180339887) % 1, lane = floor > 0 ? Number(walk.lanes[floor - 1] ?? 1) - 1 : 0, jitter = ((walk.place * 0.7548776662) % 1) - 0.5;
    const last = floor === walk.lanes.length, high = floor + (last || floor > this.floors ? jitter * 0.72 : 0);
    return [this.left + (0.04 + 0.92 * spread) * this.wide + lane * this.wide * 0.028, this.y(high)];
  }
  y(floor) { return this.high - 16 - (floor / (this.floors + 1.4)) * (this.high - 24); }
  size() {
    const box = this.box.getBoundingClientRect(), dots = Math.min(2, devicePixelRatio || 1);
    Object.assign(this, { left: 34, wide: box.width - 46, high: box.height, dots });
    for (const c of [this.canvas, this.still]) { c.width = Math.round(box.width * dots); c.height = Math.round(box.height * dots); }
    this.pen = this.canvas.getContext("2d"); this.old = this.still.getContext("2d");
    for (const pen of [this.pen, this.old]) pen.scale(dots, dots);
    this.list.replaceChildren(...Array.from({ length: this.floors }, (_, i) => el("li", { style: `top:${this.y(i + 1)}px`, textContent: i + 1 })));
    if (this.lost) this.lost.style.top = `${this.y(this.floors)}px`;
    this.show();
  }
  clear() { this.moving = []; this.ends = []; this.old.clearRect(0, 0, 9999, 9999); this.draw(); }
  show() { this.clear(); for (const walk of this.shown() ?? []) this.send(walk, false); this.draw(); }
  send(walk, live) {
    if (live && !calm) { this.moving.push({ walk, from: performance.now() + Math.random() * 500 }); this.go(); } else this.settle(walk);
  }
  thread(pen, walk, upto) {
    const points = [], floors = walk.lanes.length + (walk.by ? 0 : 1), whole = Math.min(floors, Math.floor(upto));
    for (let f = 0; f <= whole; f++) points.push(this.at(walk, f));
    if (whole < floors) { const [a, b] = [this.at(walk, whole), this.at(walk, whole + 1)], t = upto - whole; points.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
    pen.beginPath(); pen.moveTo(...points[0]);
    for (let i = 1; i < points.length; i++) { const [a, b] = [points[i - 1], points[i]], mid = (a[1] + b[1]) / 2; pen.bezierCurveTo(a[0], mid, b[0], mid, b[0], b[1]); }
    pen.stroke();
    return points.at(-1);
  }
  settle(walk) {
    const pen = this.old, won = !walk.by;
    pen.lineWidth = 1; pen.strokeStyle = won ? "rgba(200,224,110,.26)" : "rgba(232,186,110,.3)";
    const [x, y] = this.thread(pen, walk, 99);
    this.light(pen, x, y, won ? "#d8f07a" : walk.cut ? "#c9b8ff" : "#ff8a3c"); this.ends.push({ x, y, walk });
  }
  light(pen, x, y, colour) {
    pen.globalCompositeOperation = "lighter"; pen.fillStyle = colour;
    pen.globalAlpha = 0.16; pen.beginPath(); pen.arc(x, y, 6, 0, 7); pen.fill();
    pen.globalAlpha = 0.95; pen.beginPath(); pen.arc(x, y, 1.9, 0, 7); pen.fill();
    pen.globalAlpha = 1; pen.globalCompositeOperation = "source-over";
  }
  go() { if (!this.running) { this.running = true; requestAnimationFrame(() => this.frame()); } }
  frame() {
    const now = performance.now(), left = [];
    this.moving = this.moving.filter((m) => { m.upto = Math.max(0, (now - m.from) / 62); if (m.upto < m.walk.lanes.length + (m.walk.by ? 0 : 1)) { left.push(m); return true; } this.settle(m.walk); return false; });
    this.draw(); this.running = false;
    if (left.length) this.go();
  }
  draw() {
    const pen = this.pen;
    pen.clearRect(0, 0, 9999, 9999); pen.drawImage(this.still, 0, 0, this.still.width / this.dots, this.still.height / this.dots);
    pen.lineWidth = 1.3; pen.strokeStyle = "rgba(255,226,160,.55)";
    for (const { walk, upto } of this.moving) if (upto) { const [x, y] = this.thread(pen, walk, upto); this.light(pen, x, y, "#fff3c4"); }
  }
  near(event) {
    const box = this.canvas.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    let best = null, far = 14 ** 2;
    for (const end of this.ends) { const d = (end.x - x) ** 2 + (end.y - y) ** 2; if (d < far) { far = d; best = end.walk; } }
    return best;
  }
}

// The wood behind the climb: a year from the bottom to the top, at night, so that the lights are seen.
function trees() {
  const names = ["winter", "autumn", "summer", "spring"], bands = names.map((n, i) => `<stop offset="${(i + 0.5) / 4}" stop-color="${SEASON[n].near}"/>`).join("");
  const trunk = (x, w, tone) => `<path d="M${x} -10C${x + 14} 260 ${x - 12} 560 ${x - w} 1010H${x + w * 2}C${x + w} 560 ${x + w + 10} 260 ${x + w} -10Z" fill="${tone}"/>`;
  const leaves = Array.from({ length: 90 }, (_, i) => { const x = (i * 137.5) % 600, y = (i * 311) % 1000; return leaf(x, y, 0.9, (i * 47) % 360, SEASON[names[Math.min(3, Math.floor(y / 250))]].leaf); }).join("");
  return `<svg viewBox="0 0 600 1000" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs><linearGradient id="year" x2="0" y2="1">${bands}</linearGradient></defs><rect width="600" height="1000" fill="url(#year)"/>${[40, 150, 265, 390, 520].map((x) => trunk(x, 26, "#0003")).join("")}${[95, 330, 470].map((x) => trunk(x, 40, "#0005")).join("")}<g opacity=".55">${leaves}</g><rect width="600" height="1000" fill="#15132c" opacity=".68"/></svg>`;
}
