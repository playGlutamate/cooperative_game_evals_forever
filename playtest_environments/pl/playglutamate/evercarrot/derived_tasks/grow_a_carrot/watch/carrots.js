// Several carrots live the same steps side by side. A click bites all of them at the same place.
const told = JSON.parse(document.getElementById("told").textContent);
const LIFE = 500, BITTEN = 400, PACE = 40, SEEN = 6;
const by = (id) => document.getElementById(id);
let pots = [], step = 0, part = 0, last = performance.now(), quiet = 0, rounds = [];

const words = (error) => (error === undefined ? "" : `error ${error.toFixed(4)}`);

function pot(shown) {
  const box = document.createElement("figure"), canvas = document.createElement("canvas");
  const text = document.createElement("p"), name = document.createElement("b"), state = document.createElement("span");
  box.className = "pot";
  canvas.setAttribute("aria-label", shown.name);
  name.textContent = shown.name;
  text.append(name, state);
  box.append(canvas, text);
  const one = { ...shown, box, canvas, state, rule: net(shown.net) };
  canvas.addEventListener("pointerdown", (event) => {
    const frame = canvas.getBoundingClientRect(), at = place(canvas), sharp = canvas.width / frame.width;
    const x = Math.round(((event.clientX - frame.left) * sharp - at.left) / at.cell - 0.5);
    const y = Math.round(((event.clientY - frame.top) * sharp - at.top) / at.cell - 0.5);
    hurt((field) => bite(field, x, y, 4));
    by("message").textContent = pots.length > 1 ? "You bit all of them at the same place" : "You bit it";
  });
  plant(one);
  return one;
}

function plant(one) {
  one.before = one.field = oneCell();
  one.said = "";
}

function hurt(how) {
  for (const one of pots) one.before = one.field = how(one.field, one);
  quiet = 0;
}

/** The bite that the grader gives this carrot. */
function graded(field, one) {
  if (!one.bite.cut) return bite(field, one.bite.x, one.bite.y, one.bite.radius);
  const left = Float64Array.from(field), [a, b] = one.bite.cut;
  for (let cell = 0; cell < SIZE * SIZE; cell++) {
    const x = cell % SIZE, y = Math.floor(cell / SIZE);
    if ((x - one.bite.x) * a + (y - one.bite.y) * b > 0) left.fill(0, cell * CHANNELS, (cell + 1) * CHANNELS);
  }
  return left;
}

function wrong(field) {
  let sum = 0;
  for (let cell = 0; cell < SIZE * SIZE; cell++) {
    for (let c = 0; c < 4; c++) {
      const v = Math.max(0, Math.min(1, field[cell * CHANNELS + c] / ONE));
      sum += (v - told.wanted[cell * 4 + c]) ** 2;
    }
  }
  return sum / (SIZE * SIZE * 4);
}

const LINES = { 0: "One living cell each", 64: "Grown. Now they have to stay as they are", 400: "Bitten", 408: "Do they heal?" };

function pass() {
  if (step === LIFE) {
    if (quiet < 3) return; // somebody is biting: let them see it heal
    step = 0;
    renew();
    pots.forEach(plant);
  }
  if (step === BITTEN) hurt(graded);
  if (LINES[step]) by("message").textContent = LINES[step];
  for (const one of pots) {
    one.before = one.field;
    one.field = grow(one.field, one.rule, one.seed, step);
  }
  step++;
  if (step === LIFE) {
    quiet = 0; // time to look at them
    const right = pots.filter((one) => wrong(one.field) <= told.mark).length;
    by("message").textContent = `${right} of ${pots.length} are right, with an error of ${told.mark} or less`;
  }
}

let clock = 0;
function frame(time) {
  const passed = Math.min(0.1, (time - last) / 1000);
  last = time;
  quiet += passed;
  clock += passed;
  part += passed * PACE;
  // After the last step they live on, so that a bite still heals.
  for (let done = 0; part >= 1 && done < 3; part--, done++) {
    if (step === LIFE && quiet < 3) {
      for (const one of pots) {
        one.before = one.field;
        one.field = grow(one.field, one.rule, one.seed, LIFE + Math.floor(clock * PACE));
      }
    } else pass();
  }
  part %= 1;
  for (const one of pots) {
    const sharp = Math.min(2, devicePixelRatio || 1), wide = Math.round(one.canvas.clientWidth * sharp);
    if (wide && one.canvas.width !== wide) {
      one.canvas.width = wide;
      one.canvas.height = Math.round((wide * 23) / 17);
    }
    draw(one.canvas, one.before, one.field, part);
    one.state.textContent = words(wrong(one.field));
  }
  requestAnimationFrame(frame);
}

/** Puts the newest nets into the pots, when all carrots start again. */
let shownNow = "";
function renew() {
  const wanted = told.pots ?? chosen();
  const key = wanted.map((w) => w.name).join();
  if (key === shownNow) return;
  shownNow = key;
  pots = wanted.map(pot);
  by("pots").replaceChildren(...pots.map((one) => one.box));
}

/** At most six rounds: the first ones, where most happens, the newest, and some between. */
function chosen() {
  const count = Math.min(SEEN, rounds.length), picked = new Set();
  for (let k = 0; k < count; k++) picked.add(Math.round((rounds.length - 1) * (count > 1 ? k / (count - 1) : 1) ** 1.6));
  return [...picked].map((n) => ({
    name: `Round ${rounds[n].round}, after ${Math.max(1, Math.round(rounds[n].seconds / 60))} min`,
    net: rounds[n].whole, seed: 1, bite: { x: 9, y: 9, radius: 5 },
  }));
}

function curve() {
  by("curve").hidden = false;
  const svg = by("curve").querySelector("svg"), top = 0.05, left = 52, high = 190;
  const wide = (svg.clientWidth && svg.clientWidth < 600 ? 420 : 900) - 70; // so that a phone can show the words
  svg.setAttribute("viewBox", `0 0 ${wide + 70} 240`);
  const x = (n) => left + (wide * n) / Math.max(1, rounds[0].rounds - 1), y = (v) => 14 + high * (1 - Math.min(1, v / top));
  const points = rounds.map((r, n) => `${x(n).toFixed(1)},${y(r.healed).toFixed(1)}`).join(" ");
  const lines = [0, 0.01, 0.02, 0.03, 0.04, 0.05].map(
    (v) => `<path d="M${left} ${y(v)}H${left + wide}" stroke="#3a1f3322"/><text x="0" y="${y(v) + 4}">${v.toFixed(2)}</text>`,
  );
  const end = rounds.length - 1;
  svg.innerHTML =
    `${lines.join("")}<path d="M${left} ${y(told.mark)}H${left + wide}" stroke="#3aa63f" stroke-width="2.5" stroke-dasharray="7 6"/>` +
    `<polyline points="${points}" fill="none" stroke="#d9641c" stroke-width="4" stroke-linejoin="round"/>` +
    `<circle cx="${x(end)}" cy="${y(rounds[end].healed)}" r="7" fill="#d9641c"/>` +
    `<text x="${left}" y="232">Round 1</text><text x="${left + wide}" y="232" text-anchor="end">Round ${rounds[0].rounds}</text>`;
}

async function news() {
  try {
    const more = await (await fetch(`rounds?after=${rounds.length}`)).json();
    if (more.length) {
      const first = !rounds.length;
      rounds.push(...more);
      curve();
      if (first) renew();
    }
  } catch { /* the training has ended and its server with it: the carrots live on */ }
  setTimeout(news, 3000);
}

by("title").textContent = told.title;
by("note").textContent = told.note;
if (told.pots) renew();
else {
  by("message").textContent = "The first round takes about a minute";
  news();
}
requestAnimationFrame(frame);
