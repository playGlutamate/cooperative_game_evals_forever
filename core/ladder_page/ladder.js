"use strict";
// Draws the stairs and tells about one step at a time. Words from records reach the page as text only, and the way to run a
// model that the reader picks is remembered by this page alone.

const $ = (id) => document.getElementById(id), told = JSON.parse($("told").textContent), { steps } = told;
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(Boolean)); return e; };
const narrow = matchMedia("(max-width: 900px)"), calm = matchMedia("(prefers-reduced-motion: reduce)"), hovers = matchMedia("(hover: hover)");
const TREE = 124, SHORT = 2, WORDS = 228; // the room beside the stairs and below them, and how many attempts are listed at once
let chosen = told.next.step, way = told.way, stands = false;

function command(text, then) {
  const code = el("code", {}, ...text.split(" ").flatMap((word, i) => [i && " ", el("span", { textContent: word })])), button = el("button", { type: "button", textContent: "Copy" });
  button.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { getSelection().selectAllChildren(code); button.textContent = "Selected"; }
    then?.(); setTimeout(() => { button.textContent = "Copy"; }, 1600);
  });
  return el("div", { className: "command" }, code, button);
}
const bestOf = (step) => step.own.find((o) => o.run === step.best), score = (own) => `${Math.round(own.score * 100)} of 100`, upper = (text) => text[0].toUpperCase() + text.slice(1);

const buttons = steps.map((step, n) => {
  const best = bestOf(step), picture = el("img", { src: step.picture, alt: "", width: 480, height: 300 });
  const button = el("button", { type: "button" }, best && el("span", { className: `mine ${best.passed ? "passed" : "failed"}`, textContent: best.passed ? "You passed it" : `Your best: ${score(best)}` }), el("span", { className: "picture" }, picture, el("span", { className: "number", textContent: n + 1 })), el("strong", { className: "title", textContent: step.title }));
  // It moves while somebody points at it or has the focus on it. Where nothing can point, the chosen one moves.
  const move = (on) => { const src = on && step.moving && !calm.matches ? step.moving : step.picture; if (picture.getAttribute("src") !== src) picture.src = src; };
  button.addEventListener("pointerenter", () => { if (hovers.matches) move(true); }); button.addEventListener("pointerleave", () => { if (hovers.matches) move(button.matches(":focus-visible")); });
  button.addEventListener("focus", () => { if (button.matches(":focus-visible")) move(true); }); button.addEventListener("blur", () => { if (hovers.matches || chosen !== n) move(false); });
  button.addEventListener("click", () => choose(n)); return Object.assign(button, { move });
});
$("steps").append(...buttons.map((b, n) => { const li = el("li", {}, b); li.style.setProperty("--n", n); return li; }));

function own(step) {
  const list = step.own, posted = step.posted ? `${step.posted} ${step.posted === 1 ? "is" : "are"} posted here: ${step.tried}.` : "Nobody has posted one here yet.";
  if (!list.length) return [el("p", { textContent: "You have not tried this step yet." }), el("p", { className: "soft", textContent: posted })];
  const best = bestOf(step), shown = [best, ...list.filter((o) => o !== best)].filter(Boolean).slice(0, SHORT);
  return [el("ul", { className: "own" }, ...shown.map((o) => el("li", {},
    el("b", { className: o.passed ? "passed" : "failed", textContent: `${o.passed ? "Passed" : `Not passed, score ${score(o)}`}${o === best && list.length > 1 ? ", your best" : ""}` }),
    el("small", { textContent: `${o.model}, ${o.when}: ${o.summary}${o.current ? "" : ". The task has changed since, so it does not count"}` }),
    o.href ? el("a", { href: o.href, target: "_blank", rel: "noopener", textContent: "Watch" }) : told.again && o.watch && command(o.watch)))),
    list.length > SHORT && el("p", { className: "soft", textContent: `${list.length - SHORT} more in runs/.` })];
}

// How to have a model attempt it, and once the command is copied, what will happen.
function run(step) {
  const box = el("div"), after = el("p", { className: "soft", role: "status" });
  const fill = () => {
    const now = told.ways.find((w) => w.id === way);
    const then = () => { after.textContent = `Paste it into a terminal, in the folder of this repository. It takes at most ${step.minutes} minutes, and then the grading. ${way === "agent" ? "Ctrl+C ends it early, and grades what there is." : "Ctrl+C stops it and the model, and nothing is recorded."} ${told.again ? `Then make this page again: ${told.again}` : "Then reload this page to see the result."}`; };
    after.replaceChildren("Once before: ", el("code", { textContent: now.setup }), `. ${now.words}`);
    box.replaceChildren(el("h3", { textContent: "Have a model attempt it, on your own plan or server" }), el("div", { className: "ways" }, ...told.ways.map((w) => { const b = el("button", { type: "button", textContent: w.label }); b.setAttribute("aria-pressed", String(w.id === way)); b.addEventListener("click", () => { way = w.id; fill(); box.querySelector('.ways [aria-pressed="true"]').focus(); }); return b; })), command(now.command.replace("{task}", step.name), then), after);
  };
  fill(); return box;
}

function choose(n) {
  const step = steps[n], before = chosen; chosen = n;
  buttons.forEach((b, k) => b.setAttribute("aria-pressed", String(k === n)));
  if (!hovers.matches) { buttons[before].move(false); buttons[n].move(true); }
  $("one").replaceChildren(
    el("div", {}, el("h2", { textContent: `${n + 1}. ${step.title}` }), step.passes && el("p", { textContent: `To pass: ${step.passes[0].toLowerCase()}${step.passes.slice(1)}.` }), el("p", { className: "soft", textContent: `${[upper(step.limits), ...step.needs].join("; ")}.` })),
    el("div", {}, el("h3", { textContent: "Your attempts" }), ...own(step)), run(step));
  place();
}

// On a phone the words about a step open below it.
function place() { if (narrow.matches) buttons[chosen].after($("one")); else if ($("steps").nextElementSibling !== $("one")) $("steps").after($("one")); if (stands) draw(); }

function guide() {
  const { next, begun, posted } = told, first = el("div");
  if (begun) { const go = el("button", { type: "button", className: "go", textContent: `Show step ${next.step + 1}` }); go.addEventListener("click", () => { choose(next.step); buttons[next.step].focus(); }); first.append(go); }
  else first.append(el("p", { textContent: "It needs Docker and a model. To see where the stairs lead, you need neither:" }), told.watch ? el("a", { className: "go", href: told.watch, target: "_blank", rel: "noopener", textContent: "Watch a bot win the whole game" }) : command(told.look));
  $("lead").textContent = begun ? `A light burns where you have passed: ${steps.filter((s) => bestOf(s)?.passed).length} of ${steps.length}.` : "Each step is a task for a model of your choice.";
  $("next").replaceChildren(el("h2", { textContent: next.words }), first);
  $("foot").replaceChildren(el("b", { textContent: posted ? `${posted} ${posted === 1 ? "attempt is" : "attempts are"} posted in this repository. ` : "No model has an official result on any of these steps. " }), "The pictures show our own bots. The order is what we expect, and not measured. Your attempts come from runs/.");
}

// Only a page that comes from this computer can say what is ready on it.
async function ready() {
  if (told.again) return;
  try {
    const { ok, detail, fix } = await (await fetch("/ready")).json(), line = el("p", { className: "soft", id: "docker" });
    if (ok) { if (told.begun) return; line.textContent = "Docker is ready on this computer."; } else line.replaceChildren(`Docker: ${detail}. To fix it: `, el("code", { textContent: fix }));
    $("next").append(line); size();
  } catch { /* The page is as good without it. */ }
}

// The land: blocks in the colours of the depths, a night that turns into morning, and the tree where the stairs end.
const hash = (x, y) => { let h = (x * 374761393 + y * 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }, one = (list, r) => list[Math.floor(r * list.length)];
function draw() {
  if (narrow.matches) return;
  const canvas = $("land"), W = canvas.clientWidth, H = canvas.clientHeight, dots = Math.min(2, devicePixelRatio || 1), pen = canvas.getContext("2d"), { top, rise } = stands, B = 16, L = 12, wide = (W - TREE) / steps.length;
  canvas.width = W * dots; canvas.height = H * dots; pen.scale(dots, dots);
  const sky = pen.createLinearGradient(0, 0, W, H * 0.25); [[0, "#141a3a"], [0.35, "#2f2f64"], [0.62, "#7a4d7c"], [0.82, "#e08a66"], [1, "#ffd08a"]].forEach(([at, c]) => sky.addColorStop(at, c)); pen.fillStyle = sky; pen.fillRect(0, 0, W, H);
  for (let i = 0; i < 90; i++) { const x = hash(i, 1) * W * 0.62, s = hash(i, 3) > 0.8 ? 3 : 2; pen.fillStyle = `rgba(255,248,234,${(1 - x / (W * 0.66)) * 0.8})`; pen.fillRect(x, hash(i, 2) * top, s, s); }
  const ground = (x) => top - Math.min(steps.length - 1, Math.floor((x + B / 2) / wide)) * rise + 8;
  // The tree that the whole game is about, in bloom beside the last step. Its leaves reach over that step's picture.
  const foot = ground(W), tx = W - 62, crown = Math.max(74, foot - (wide - 20) * 0.625 - 82), reach = 7;
  for (let y = crown; y < foot; y += L) for (const x of [-L, 0]) { pen.fillStyle = one(["#6b4138", "#5b3a34", "#774a3e"], hash(x, y | 0)); pen.fillRect(tx + x, y, L + 0.5, L + 0.5); }
  for (let x = -reach - 5; x <= 4; x++) for (let y = -5; y <= 4; y++) if (Math.hypot((x + 4) / (reach + 1.6), y / 5.2) + hash(x + 40, y + 40) * 0.2 < 1) { pen.fillStyle = one(["#ff9fc6", "#ffb9d6", "#f57fb0", "#ffd3e4"], hash(x, y + 9)); pen.fillRect(tx + x * L, crown + y * L, L + 0.5, L + 0.5); }
  for (let x = 0; x < W; x += B) {
    const from = ground(x), column = x / B;
    for (let y = from, k = 0; y < H; y += B, k++) {
      const r = hash(column, k), deep = (y - from) / 190 + r * 0.25;
      pen.fillStyle = one(k === 0 ? ["#6bbf59", "#5cae4e", "#79cc62"] : k < 3 ? ["#7a5138", "#6f4932", "#845a3f"] : deep < 1 ? ["#5c5568", "#544d60", "#645d71"] : ["#2b2138", "#31263f", "#261d32"], r);
      pen.fillRect(x, y, B + 0.5, B + 0.5); if (k === 0) { pen.fillStyle = "#4b8f41"; pen.fillRect(x, y + B - 4, B + 0.5, 4); }
      if (k > 5 && r > 0.975) { pen.fillStyle = one(["#ffcf70", "#8be0d0", "#ff8fb8"], hash(k, column)); pen.fillRect(x + 4, y + 4, 4, 4); pen.fillRect(x + 9, y + 8, 4, 4); }
    }
  }
  // A torch at the front of each step, lit where the reader passed.
  steps.forEach((step, n) => {
    const x = n * wide + 6, y = ground(n * wide + B), lit = bestOf(step)?.passed; if (!n && !lit) return;
    pen.fillStyle = "#4a3226"; pen.fillRect(x - 2, y - 22, 5, 22); pen.fillStyle = lit ? "#fff3b0" : "#2a2230"; pen.fillRect(x - 3, y - 29, 7, 8);
    if (lit) { const glow = pen.createRadialGradient(x, y - 25, 2, x, y - 25, 70); glow.addColorStop(0, "rgba(255,214,110,.8)"); glow.addColorStop(1, "rgba(255,180,70,0)"); pen.fillStyle = glow; pen.fillRect(x - 70, y - 95, 140, 140); }
  });
}

// Everything in one screen if it is high enough: the stairs get what the words leave.
function size() {
  const s = $("steps").style, picture = ((document.documentElement.clientWidth - TREE) / steps.length - 14) * 0.625, words = document.querySelector("header").offsetHeight, room = innerHeight - $("foot").offsetHeight - WORDS - 14 - 32;
  const third = words + picture + 60; // where the third step must at least stand, below the words
  let top = Math.max(room, picture + 360), rise = Math.max(24, Math.min(58, (top - picture - 8 - 136) / (steps.length - 1)));
  if (top - rise * 2 < third) { rise = Math.max(24, Math.min(rise, (top - third) / 2)); top = Math.max(top, third + rise * 2); }
  stands = { top, rise }; s.setProperty("--rise", `${rise}px`); s.setProperty("--top", `${top}px`); s.setProperty("--stairs", `${top + 32}px`); place();
}

document.documentElement.style.setProperty("--beside", `${TREE}px`); $("steps").style.setProperty("--count", steps.length); $("one").style.setProperty("--words", `${WORDS}px`);
guide(); choose(chosen); size(); addEventListener("resize", size); ready();
new ResizeObserver(() => { if (stands) draw(); }).observe($("one"));
document.documentElement.dataset.ready = "yes";
