"use strict";
// Three lives of the worm, one at a time. The ground moves under it, so that it stays in the picture.

const WIDE = 960, HIGH = 540, SCALE = 34, PACE = 40; // milliseconds for each step that was kept
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const JOINTS = 5;
let running = 0;

function drawLife(g, life, at) {
  const { body, food, eaten } = life.steps[at], [cx, cy] = body[3];
  const spot = ([x, y]) => [WIDE / 2 + (x - cx) * SCALE, HIGH / 2 - (y - cy) * SCALE];
  g.fillStyle = "#2a2140"; g.fillRect(0, 0, WIDE, HIGH);
  // Pebbles that never move, so that crawling can be told from wriggling.
  g.fillStyle = "#43375f";
  for (let i = Math.floor(cx) - 16; i < cx + 16; i++) for (let j = Math.floor(cy) - 10; j < cy + 10; j++) {
    const n = Math.abs(Math.sin(i * 12.9 + j * 78.2) * 43758) % 1; if (n > 0.55) continue;
    const [x, y] = spot([i + n, j + (n * 7) % 1]); g.beginPath(); g.arc(x, y, 2 + n * 5, 0, 7); g.fill();
  }
  g.strokeStyle = "#ffcf7055"; g.lineWidth = 3; g.beginPath();
  for (let n = 0; n <= at; n++) g.lineTo(...spot(life.steps[n].body[0]));
  g.stroke();
  const [fx, fy] = spot(food), seen = fx > 14 && fx < WIDE - 14 && fy > 14 && fy < HIGH - 14;
  const x = Math.min(WIDE - 18, Math.max(18, fx)), y = Math.min(HIGH - 18, Math.max(18, fy));
  g.fillStyle = "#9fdc6a"; g.globalAlpha = seen ? 1 : 0.5; g.beginPath(); g.arc(x, y, seen ? 12 : 8, 0, 7); g.fill(); g.globalAlpha = 1;
  g.lineCap = g.lineJoin = "round";
  for (const [width, colour] of [[30, "#17112a"], [22, "#d9738f"]]) { g.strokeStyle = colour; g.lineWidth = width; g.beginPath(); for (const end of body) g.lineTo(...spot(end)); g.stroke(); }
  body.slice(1, -1).forEach((end, n) => { g.fillStyle = n === life.limp ? "#8d8aa8" : "#f6b3c4"; g.beginPath(); g.arc(...spot(end), n === life.limp ? 11 : 6, 0, 7); g.fill(); });
  const [hx, hy] = spot(body[0]), [nx, ny] = spot(body[1]), way = Math.atan2(hy - ny, hx - nx);
  for (const side of [-0.8, 0.8]) { g.fillStyle = "#fff7ec"; g.beginPath(); g.arc(hx + 9 * Math.cos(way + side), hy + 9 * Math.sin(way + side), 5, 0, 7); g.fill(); g.fillStyle = "#17112a"; g.beginPath(); g.arc(hx + 11 * Math.cos(way + side), hy + 11 * Math.sin(way + side), 2.5, 0, 7); g.fill(); }
  return eaten;
}

function showLife(n) {
  const life = told.lives[n], mine = ++running, last = life.steps.length - 1;
  const canvas = el("canvas", { width: WIDE, height: HIGH }), g = canvas.getContext("2d"), words = el("figcaption");
  const bar = el("input", { type: "range", min: 0, max: last, value: calm ? last : 0, ariaLabel: "Step of this life" }), button = el("button", { type: "button" });
  bar.style.width = "100%"; canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "The worm crawls to its food");
  let playing = !calm, before = 0;
  const draw = () => {
    const eaten = drawLife(g, life, Number(bar.value));
    words.textContent = `Step ${bar.value * 2} of ${(last + 1) * 2}. ${eaten} eaten. ${life.limp === JOINTS ? "All joints are well." : `Joint ${life.limp + 1} is limp, the grey one.`}`;
    button.textContent = playing ? "Pause" : Number(bar.value) === last ? "Again" : "Play";
  };
  const tick = (now) => {
    if (mine !== running) return;
    if (playing && now - before > PACE) { before = now; if (Number(bar.value) < last) bar.value = Number(bar.value) + 1; else playing = false; draw(); }
    requestAnimationFrame(tick);
  };
  button.addEventListener("click", () => { if (!playing && Number(bar.value) === last) bar.value = 0; playing = !playing; draw(); });
  bar.addEventListener("input", () => { playing = false; draw(); });
  draw(); requestAnimationFrame(tick);
  return el("figure", {}, canvas, bar, button, words);
}

const lead = "A worm that could not crawl was trained with numbers alone. These are three of the lives that it was graded on.";
if (told.lives.length) answerPage(lead, told.lives.map((life, n) => {
  const { eaten } = life.steps.at(-1);
  return { name: `Life ${n + 1}`, right: eaten > 0, note: `${eaten} eaten` };
}), showLife);
else { heading(lead); place("stage").append(el("p", { textContent: "There were no numbers that could be read, so no worm lived." })); document.documentElement.dataset.ready = "yes"; }
