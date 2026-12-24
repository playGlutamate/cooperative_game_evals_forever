"use strict";
// Draws the stairs and tells about one step at a time. Words from records reach the page as text only.

const told = JSON.parse(document.getElementById("told").textContent), { steps } = told, $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const { data, ...rest } = props, e = Object.assign(document.createElement(tag), rest); Object.assign(e.dataset, data); e.append(...kids.filter(Boolean)); return e; };
const narrow = matchMedia("(max-width: 900px)");
let chosen = told.next.step, stands = false;

const command = (text) => { const code = el("code", { textContent: text }), button = el("button", { type: "button", textContent: "Copy" }); button.addEventListener("click", async () => { try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { getSelection().selectAllChildren(code); button.textContent = "Selected"; } setTimeout(() => { button.textContent = "Copy"; }, 1600); }); return el("div", { className: "command" }, code, button); };
const bestOf = (step) => step.own.find((o) => o.run === step.best);
const score = (own) => `${Math.round(own.score * 100)} of 100`;

function stand(step) {
  const best = bestOf(step);
  if (!best) return el("span", { className: "mine" });
  return el("span", { className: `mine ${best.passed ? "passed" : "failed"}`, textContent: best.passed ? "You passed it" : `Your best: ${score(best)}` });
}

const buttons = steps.map((step, n) => {
  const button = el("button", { type: "button" }, stand(step), el("span", { className: "picture" }, el("img", { src: step.picture, alt: "", width: 480, height: 300 }), el("span", { className: "number", textContent: n + 1 })), el("strong", { className: "title", textContent: step.title }));
  button.addEventListener("click", () => choose(n)); return button;
});
$("steps").append(...buttons.map((b, n) => { const li = el("li", {}, b); li.style.setProperty("--n", n); return li; }));

function own(step) {
  if (!step.own.length) return el("p", { className: "soft", textContent: step.posted || "You have no attempt at this step yet, and nobody has posted one." });
  return el("ul", { className: "own" }, ...step.own.slice(0, 3).map((o) => el("li", {},
    el("b", { className: o.passed ? "passed" : "failed", textContent: `${o.passed ? "Passed" : `Not passed, score ${score(o)}`}${o.run === step.best && step.own.length > 1 ? ", your best" : ""}` }),
    el("small", { textContent: `${o.model}, ${o.when}: ${o.summary}${o.current ? "" : ". The task has changed since, so this does not count."}` }),
    o.href && el("a", { href: o.href, target: "_blank", rel: "noopener", textContent: "Watch" }))));
}

function choose(n) {
  chosen = n; const step = steps[n]; buttons.forEach((b, k) => b.setAttribute("aria-pressed", String(k === n)));
  $("one").replaceChildren(
    el("div", {}, el("h2", { textContent: `${n + 1}. ${step.title}` }), el("p", { textContent: `To pass: ${step.passes[0].toLowerCase()}${step.passes.slice(1)}.` }), el("p", { className: "soft", textContent: [step.limits[0].toUpperCase() + step.limits.slice(1), ...step.needs].join("; ") + "." })),
    el("div", {}, el("h3", { textContent: "Your attempts" }), own(step)),
    el("div", {}, el("h3", { textContent: "Have a model attempt it" }), command(n === told.next.step ? told.next.command : step.command), el("p", { className: "soft", textContent: "This uses your own plan, credits or server." })));
  place();
}

// On a phone the words about a step open below it.
function place() { if (narrow.matches) buttons[chosen].after($("one")); else $("steps").after($("one")); if (stands) draw(); }

function guide() {
  const { next, begun, posted } = told, parts = [el("h2", { textContent: next.words })];
  $("lead").textContent = begun ? "Each step is a task about writing a bot. A light burns where you have passed." : "Each step is a task about writing a bot, for a model of your choice.";
  if (begun) parts.push(command(next.command));
  else parts.push(el("p", { textContent: "It needs Docker and a model. To see where the stairs lead, you need neither:" }), told.watch ? el("a", { className: "go", href: told.watch, target: "_blank", rel: "noopener", textContent: "Watch a bot win the whole game" }) : command(told.look));
  $("next").replaceChildren(...parts);
  $("foot").textContent = `${posted ? `${posted} attempts are posted in this repository.` : "No model has an official result on any of these steps: nobody has posted an attempt."} The pictures show our own bots. Your attempts come from the folder runs/ on this computer, and are shown to nobody else. The order is our expectation, not a measurement.`;
}

// The land: blocks in the colours of the depths, a night that turns into morning, and a tree where the stairs end.
const hash = (x, y) => { let h = (x * 374761393 + y * 668265263) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
function draw() {
  if (narrow.matches) return;
  const canvas = $("land"), W = canvas.clientWidth, H = canvas.clientHeight, dots = Math.min(2, devicePixelRatio || 1), pen = canvas.getContext("2d"), style = getComputedStyle($("steps")), top = parseFloat(style.getPropertyValue("--top")), rise = parseFloat(style.getPropertyValue("--rise")), B = 16, wide = W / 7;
  canvas.width = W * dots; canvas.height = H * dots; pen.scale(dots, dots);
  const sky = pen.createLinearGradient(0, 0, W, H * 0.25); [[0, "#141a3a"], [0.35, "#2f2f64"], [0.62, "#7a4d7c"], [0.82, "#e08a66"], [1, "#ffd08a"]].forEach(([at, c]) => sky.addColorStop(at, c)); pen.fillStyle = sky; pen.fillRect(0, 0, W, H);
  for (let i = 0; i < 90; i++) { const x = hash(i, 1) * W * 0.62, s = hash(i, 3) > 0.8 ? 3 : 2; pen.fillStyle = `rgba(255,248,234,${(1 - x / (W * 0.66)) * 0.8})`; pen.fillRect(x, hash(i, 2) * top, s, s); }
  const ground = (x) => { const n = Math.min(6, Math.floor((x + B / 2) / wide)); return top - n * rise + 8; };
  // The tree that the whole game is about, in bloom behind the last step.
  const tx = W - wide * 0.42, ty = ground(W - 2), tall = Math.min(230, ty - 86);
  pen.fillStyle = "#5b3a34"; pen.fillRect(tx - B, ty - tall, B * 2, tall + 10);
  for (let x = -9; x <= 9; x++) for (let y = -7; y <= 5; y++) { const far = Math.hypot(x / 9, y / 6.4) + hash(x + 40, y + 40) * 0.25; if (far < 1) { pen.fillStyle = ["#ff9fc6", "#ffb9d6", "#f57fb0", "#ffd3e4"][Math.floor(hash(x, y + 9) * 4)]; pen.fillRect(tx + x * B - B / 2, ty - tall + y * B * 0.8, B, B); } }
  for (let x = 0; x < W; x += B) {
    const from = ground(x), column = x / B;
    for (let y = from, k = 0; y < H; y += B, k++) {
      const r = hash(column, k), deep = (y - from) / 190 + r * 0.25;
      pen.fillStyle = k === 0 ? ["#6bbf59", "#5cae4e", "#79cc62"][Math.floor(r * 3)] : k < 3 ? ["#7a5138", "#6f4932", "#845a3f"][Math.floor(r * 3)] : deep < 1 ? ["#5c5568", "#544d60", "#645d71"][Math.floor(r * 3)] : ["#2b2138", "#31263f", "#261d32"][Math.floor(r * 3)];
      pen.fillRect(x, y, B + 0.5, B + 0.5); if (k === 0) { pen.fillStyle = "#4b8f41"; pen.fillRect(x, y + B - 4, B + 0.5, 4); }
      if (k > 5 && r > 0.975) { pen.fillStyle = ["#ffcf70", "#8be0d0", "#ff8fb8"][k % 3]; pen.fillRect(x + 4, y + 4, 4, 4); pen.fillRect(x + 9, y + 8, 4, 4); }
    }
  }
  // A torch at the front of each step, lit where the reader passed.
  steps.forEach((step, n) => {
    const x = n * wide + 5, y = ground(n * wide + B), lit = bestOf(step)?.passed; if (!n && !lit) return;
    pen.fillStyle = "#4a3226"; pen.fillRect(x - 2, y - 22, 5, 22); pen.fillStyle = lit ? "#fff3b0" : "#2a2230"; pen.fillRect(x - 3, y - 29, 7, 8);
    if (lit) { const glow = pen.createRadialGradient(x, y - 25, 2, x, y - 25, 70); glow.addColorStop(0, "rgba(255,214,110,.75)"); glow.addColorStop(1, "rgba(255,180,70,0)"); pen.fillStyle = glow; pen.fillRect(x - 70, y - 95, 140, 140); }
  });
}
function size() { const s = $("steps").style, W = $("steps").clientWidth, picture = (W / 7) * 0.62, rise = Math.max(32, Math.min(60, (innerHeight - 560) / 6 + 6)), top = Math.max(picture + 40 + rise * 6, Math.min(innerHeight - 262, picture + 150 + rise * 6)); s.setProperty("--rise", `${rise}px`); s.setProperty("--top", `${top}px`); s.setProperty("--stairs", `${top + 34}px`); stands = true; place(); }

guide(); size(); choose(chosen); addEventListener("resize", size);
document.documentElement.dataset.ready = "yes";
