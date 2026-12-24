"use strict";
// Three lives of the worm, one at a time. The ground moves under it, so that it stays in the picture.

const PACE = 45; // milliseconds for each step that was kept
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const JOINTS = 5;
let running = 0;

function showLife(n) {
  const life = told.lives[n], mine = ++running, last = life.steps.length - 1;
  const canvas = el("canvas"), burrow = new Worm.Burrow(canvas, { scale: 40 }), words = el("figcaption");
  const bar = el("input", { type: "range", min: 0, max: last, value: calm ? last : 0, ariaLabel: "Step of this life" }), button = el("button", { type: "button" });
  burrow.show(life); canvas.style.cssText = "height: min(60vh, 56vw); min-height: 240px"; bar.style.width = "100%"; canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "The worm crawls to its food");
  let playing = !calm, before = 0, at = Number(bar.value), looked = "";
  const draw = (dt = 0) => {
    const { eaten } = burrow.draw(at, dt, calm ? 0 : performance.now() / 1000);
    bar.value = Math.floor(at);
    words.textContent = `Step ${bar.value * 2} of ${(last + 1) * 2}. ${eaten} eaten. ${life.limp === JOINTS ? "All joints are well." : `Joint ${life.limp + 1} is limp, the grey one.`}`;
    button.textContent = playing ? "Pause" : Number(bar.value) === last ? "Again" : "Play";
  };
  const tick = (now) => {
    if (mine !== running) return;
    const dt = Math.min(100, now - before); before = now;
    if (playing) { at = Math.min(last, at + dt / PACE); if (at === last) playing = false; draw(dt / 1000); }
    // The picture is only as large as its place on the page, which may change.
    const size = `${canvas.clientWidth} ${canvas.clientHeight}`; if (size !== looked) { looked = size; draw(); }
    requestAnimationFrame(tick);
  };
  button.addEventListener("click", () => { if (!playing && at === last) { at = 0; burrow.eye = null; } playing = !playing; draw(); });
  bar.addEventListener("input", () => { playing = false; at = Number(bar.value); burrow.eye = null; draw(); });
  draw(); requestAnimationFrame(tick);
  return el("figure", {}, canvas, bar, button, words);
}

const lead = "A worm that could not crawl was trained with numbers alone. These are three of the lives that it was graded on.";
if (told.lives.length) answerPage(lead, told.lives.map((life, n) => {
  const { eaten } = life.steps.at(-1);
  return { name: `Life ${n + 1}`, right: eaten > 0, note: `${eaten} eaten` };
}), showLife);
else { heading(lead); place("stage").append(el("p", { textContent: "There were no numbers that could be read, so no worm lived." })); document.documentElement.dataset.ready = "yes"; }
