"use strict";
// The village from above, and four panes. A pane has only what its keeper could know. The truth is drawn on the map alone,
// and can be switched off to see what the team saw.

const style = document.createElement("style");
style.textContent = `:root { --k0: #4fd1c5; --k1: #ff8a75; --k2: #ffcf57; --k3: #bda6ff; }
main { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 20px; align-items: start; }
#map svg { display: block; width: 100%; height: auto; border-radius: 12px; } .soil text { font: 800 5px system-ui; } svg .spot text { font: 800 3.4px system-ui; text-anchor: middle; }
#panes { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; } .pane { display: flex; flex-direction: column; height: 330px; border: 2px solid color-mix(in srgb, var(--who) 45%, transparent); border-radius: 12px; background: var(--panel); overflow: hidden; } .pane.now { border-color: var(--who); box-shadow: 0 0 0 2px var(--who); }
.pane h2 { margin: 0; padding: 8px 12px; background: #0003; font-size: 16px; } .pane h2::before { content: ""; display: inline-block; width: 12px; height: 12px; margin-right: 8px; border-radius: 50%; background: var(--who); } .pane h2 em { float: right; font-style: normal; font-size: 13px; color: var(--no); }
.pane small { padding: 4px 12px 0; opacity: .85; } .pane ol { flex: 1; margin: 0; padding: 8px 12px; overflow-y: auto; list-style: none; font-size: 14px; } .pane li { margin: 0 0 7px; padding-left: 9px; border-left: 3px solid var(--from); overflow-wrap: anywhere; } .pane li.deed { font-weight: 700; } .pane li b { color: var(--from); }
#items { align-items: center; } #items input { flex: 1; min-width: 160px; accent-color: var(--gold); } #when { min-width: 13em; font-weight: 700; }
@media (max-width: 960px) { main { grid-template-columns: 1fr; } } @media (max-width: 560px) { #panes { grid-template-columns: 1fr; } .pane { height: 260px; } #items { flex-wrap: wrap; } #items button { padding: 5px 10px; } }`;
document.head.append(style);

const { turns, soil, springs, wrong, limits } = told, SVG = "http://www.w3.org/2000/svg";
const draw = (tag, attributes = {}, ...children) => { const node = document.createElementNS(SVG, tag); for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value); node.append(...children); return node; };
const ACROSS = 4, GAP = 3, CELL = limits.side + GAP, WHO = Array.from({ length: limits.keepers }, (_, k) => `var(--k${k})`);
const corner = (field) => [GAP + (field % ACROSS) * CELL, GAP + Math.floor(field / ACROSS) * CELL];
const at = (field, [column, row]) => { const [x, y] = corner(field); return [x + column - 0.5, y + row - 0.5]; };
const same = (a, b) => a[0] === b[0] && a[1] === b[1];

let now = 0, truth = true, playing = 0;

function village() {
  const done = turns.slice(0, now), svg = draw("svg", { viewBox: `0 0 ${GAP + ACROSS * CELL} ${GAP + (soil.length / ACROSS) * CELL}`, role: "img", "aria-label": "The twelve fields. The panes tell the same in words." });
  svg.append(draw("rect", { width: "100%", height: "100%", fill: "#3f6b35" }));
  soil.forEach((kind, field) => {
    const [x, y] = corner(field), label = draw("text", { x: x + 1.2, y: y + 5, fill: "#2a1c14", opacity: 0.75 });
    label.textContent = `${field + 1}`;
    const name = draw("text", { x: x + limits.side - 1, y: y + 3.6, fill: "#2a1c14", opacity: 0.7, "text-anchor": "end", style: "font: 600 2.6px system-ui" }); name.textContent = kind;
    svg.append(draw("g", { class: "soil" }, draw("rect", { x, y, width: limits.side, height: limits.side, rx: 1, fill: kind === "sand" ? "#ecd9a0" : "#b9785a" }), label, name));
  });
  for (let field = 0; field < soil.length; field++) {
    const read = done.filter((t) => t.deed === "dowse" && t.field === field), well = done.find((t) => t.deed === "dig" && t.field === field);
    if (truth) { const [x, y] = at(field, springs[field]); svg.append(draw("circle", { cx: x, cy: y, r: 2.6, fill: "#2f8fe0", opacity: 0.9 })); }
    if (well) { const [x, y] = at(field, well.spot), wet = same(well.spot, springs[field]); svg.append(draw("rect", { x: x - 1.9, y: y - 1.9, width: 3.8, height: 3.8, rx: 0.5, fill: truth ? (wet ? "#2f8fe0" : "#20160f") : "#5a5560", stroke: "#d8d3dd", "stroke-width": 0.9 })); if (truth && !wet) svg.append(draw("path", { d: `M${x - 3} ${y - 3}l6 6m0-6l-6 6`, stroke: "#ff5f4a", "stroke-width": 0.9 })); }
    // Readings of one field that do not agree are joined, because that is all the evidence there is.
    const places = read.filter((t, n) => read.findIndex((u) => same(u.spot, t.spot)) === n);
    if (places.length > 1) { const [a, b] = places.map((t) => at(field, t.spot)); svg.append(draw("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: "#0d0b1a", "stroke-width": 0.8, "stroke-dasharray": "1 .7" })); }
    places.forEach(({ spot }, order) => {
      const here = read.filter((t) => same(t.spot, spot)), [x, y] = at(field, spot);
      // Side by side above the spot, one flag for each keeper who read it. Another reading of the field gets its flags below.
      here.forEach(({ keeper }, n) => {
        const fx = Math.max(corner(field)[0] + 2, Math.min(corner(field)[0] + limits.side - 2 - (here.length - 1) * 4, x - (here.length - 1) * 2)) + n * 4, low = (spot[1] < 7) !== (order === 1), fy = low ? y + 5.2 : y - 5.2, text = draw("text", { x: fx, y: fy + 1.2, fill: "#16122b" }); text.textContent = keeper + 1;
        svg.append(draw("g", { class: "spot" }, draw("line", { x1: x, y1: y, x2: fx, y2: fy, stroke: "#16122b", "stroke-width": 0.5 }), draw("circle", { cx: fx, cy: fy, r: 2, fill: WHO[keeper], stroke: "#16122b", "stroke-width": 0.4 }), text));
      });
    });
  }
  return svg;
}

function pane(keeper) {
  const list = el("ol"), done = turns.slice(0, now), mine = done.filter((t) => t.keeper === keeper);
  const line = (from, className, ...words) => { const li = el("li", { className }, ...words); li.style.setProperty("--from", WHO[from]); list.append(li); };
  for (const { keeper: who, deed, field, spot, said } of done) {
    if (who === keeper && deed) line(who, "deed", `${deed === "dowse" ? "Its rod says" : "Digs"}: field ${field + 1}, column ${spot[0]}, row ${spot[1]}`);
    if (said) line(who, "", el("b", { textContent: who === keeper ? "Says: " : `Hears keeper ${who + 1}: ` }), said);
  }
  const used = (deed) => mine.filter((t) => t.deed === deed).length;
  const box = el("section", { className: `pane${turns[now - 1]?.keeper === keeper ? " now" : ""}` }, el("h2", {}, truth && keeper === wrong && el("em", { textContent: "its rod is wrong on clay" }), `Keeper ${keeper + 1}`), el("small", { textContent: `${limits.readings - used("dowse")} readings and ${limits.wells - used("dig")} wells left` }), list);
  box.style.setProperty("--who", WHO[keeper]);
  return box;
}

heading("Four agents share twelve fields and must believe each other, or not. Each hears only its own rod. Flags are readings, squares are wells, and blue is water.");
const slider = el("input", { type: "range", min: 0, max: turns.length, ariaLabel: "Turn" }), when = el("output", { id: "when" });
const button = (textContent, run) => { const b = el("button", { type: "button", textContent }); b.addEventListener("click", run); return b; };
const map = el("div", { id: "map" }), panes = el("div", { id: "panes" });
place("items").ariaLabel = "Turns"; place("stage").replaceChildren(map, panes);
const go = (n) => {
  now = Math.max(0, Math.min(turns.length, n)); slider.value = now;
  when.textContent = now ? `Round ${turns[now - 1].round} of ${limits.rounds}, keeper ${turns[now - 1].keeper + 1}` : "Before the first turn";
  map.replaceChildren(village()); panes.replaceChildren(...WHO.map((_, k) => pane(k)));
  for (const list of panes.querySelectorAll("ol")) list.scrollTop = list.scrollHeight;
};
const stop = () => { clearInterval(playing); playing = 0; play.textContent = "Play"; };
const play = button("Play", () => {
  if (playing) return stop();
  if (now >= turns.length) go(0);
  play.textContent = "Pause"; playing = setInterval(() => { go(now + 1); if (now >= turns.length) stop(); }, 1500);
});
const step = (by) => { stop(); go(now + by); };
const reveal = button("Hide the truth", () => { truth = !truth; reveal.textContent = truth ? "Hide the truth" : "Show the truth"; go(now); });
slider.addEventListener("input", () => { stop(); go(Number(slider.value)); });
place("items").replaceChildren(play, button("Turn back", () => step(-1)), button("Next turn", () => step(1)), slider, when, reveal);
addEventListener("keydown", (e) => { const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (by && e.target !== slider && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); step(by); } });
go(turns.length);
document.documentElement.dataset.ready = "yes";
