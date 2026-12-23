// Input, animation and messages. Every action goes to the Python server, which decides what happens.
import { drawState, loadSprites } from "./render.js";

const KEYS = {
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  w: "up", s: "down", a: "left", d: "right", z: "undo", r: "reset",
};
const DELTAS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const SLIDE_MS = 90;
const IDLE_FRAME_MS = 300;
const MAX_TILE = 96;
const WATCH_STEP_MS = 160;
const WATCH_END_MS = 1200;
const BUMP_MS = 120;
const RESULT_DELAY_MS = 900; // The win is seen on the board before the panel covers it.
const BURST_MS = 900;
const SWIPE = 24; // Pixels a finger travels before it counts as a swipe.
const CONFETTI = ["#ffd23f", "#ff5a1f", "#ff2e63", "#be6eff", "#fbf8ef"];

const canvas = document.querySelector("#board");
const ctx = canvas.getContext("2d");
const message = document.querySelector("#message");
const moves = document.querySelector("#moves");
const countdown = document.querySelector("#countdown");
const stage = document.querySelector(".stage");
const result = document.querySelector("#result");
const playtestNote = document.querySelector("#playtest-note");
const sideways = matchMedia("(min-width: 33rem) and (min-aspect-ratio: 5 / 4)"); // As in style.css.
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

let sprites;
let state;
let tile = MAX_TILE;
let slide = null; // { from, direction, start, done } while a move animates
let bump = null; // { direction, start } while the carrot knocks on something that does not move
let burst = []; // { x, y, dx, dy, start, colour } in tiles and tiles a second
let attempts = null; // { shortest, models } once loaded; the game works without it
let watching = null; // { attempt, start, step } while a posted attempt plays on the board
let queue = Promise.resolve();
let waiting = 0;

async function api(path, body) {
  const response = await fetch(`api/${path}`, body && { method: "POST", body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

/** The old state with everything that moved shifted by `amount` (0 to 1) of a tile. Looks only. */
function between({ from, direction }, amount) {
  const [dx, dy] = DELTAS[direction];
  const [px, py] = from.players[0];
  const sheepAt = (x, y) => from.sheep.findIndex((s) => s[0] === x && s[1] === y);
  const line = [];
  for (let i = 1, found; (found = sheepAt(px + dx * i, py + dy * i)) >= 0; i++) line.push(found);
  const merged = state.sheep.length < from.sheep.length && state.penned.length === from.penned.length;
  if (merged) line.pop(); // The last sheep stands still and absorbs the one behind it.
  const moved = new Set(line);
  const shift = ([x, y, ...rest]) => [x + dx * amount, y + dy * amount, ...rest];
  return {
    ...from,
    sheep: from.sheep.map((sheep, i) => (moved.has(i) ? shift(sheep) : sheep)),
    players: from.players.map((player, i) => (i === 0 ? shift(player) : player)),
  };
}

/** The carrot leans into what blocks it, and back. */
function bumped(now) {
  const amount = (now - bump.start) / BUMP_MS;
  if (amount >= 1) {
    bump = null;
    return state;
  }
  const lean = 0.14 * Math.sin(Math.PI * Math.max(0, amount));
  const [dx, dy] = DELTAS[bump.direction];
  return { ...state, players: state.players.map(([x, y], i) => (i === 0 ? [x + dx * lean, y + dy * lean] : [x, y])) };
}

/** Throw `count` bits of confetti from the middle of the pen. */
function celebrate(count) {
  if (stillness.matches) return;
  const y = state.grid.findIndex((row) => row.includes("P"));
  if (y < 0) return;
  const x = state.grid[y].indexOf("P");
  const start = performance.now();
  for (let i = 0; i < count; i++) {
    const angle = Math.random() * 2 * Math.PI;
    const speed = 1 + Math.random() * (count > 40 ? 5 : 2.5);
    burst.push({
      x: x + 0.5, y: y + 0.5, dx: speed * Math.cos(angle), dy: speed * Math.sin(angle) - 1.5, start,
      colour: CONFETTI[i % CONFETTI.length],
    });
  }
}

function drawBurst(now) {
  burst = burst.filter(({ start }) => now - start < BURST_MS);
  for (const { x, y, dx, dy, start, colour } of burst) {
    const t = Math.max(0, now - start) / 1000;
    const size = 0.13 * tile * (1 - (now - start) / BURST_MS);
    ctx.fillStyle = colour;
    ctx.fillRect((x + dx * t) * tile - size / 2, (y + dy * t + 3 * t * t) * tile - size / 2, size, size);
  }
}

/** Feedback for what a move did, so a sheep that goes in never looks like a sheep that got lost. */
function react(from) {
  if (state.status === "won") celebrate(90);
  else if (state.status === "lost") stage.classList.add("shake");
  else if (state.penned.length > from.penned.length) celebrate(24);
}

/** The state of the watched attempt at this moment. Returns to the player's own board when it is over. */
function watched(now) {
  const { attempt, start } = watching;
  const last = attempt.states.length - 1;
  const step = Math.min(last, Math.max(0, Math.floor((now - start) / WATCH_STEP_MS)));
  moves.textContent = `Moves: ${step} of ${last}`;
  if (step !== watching.step) showCountdown(attempt.states[step]);
  watching.step = step;
  if (now - start > last * WATCH_STEP_MS + WATCH_END_MS) stopWatching();
  return attempt.states[step];
}

function watch(attempt) {
  watching = { attempt, start: performance.now() };
  result.hidden = true;
  message.textContent = `Watching every try of ${attempt.model}. Press a key or tap the board to stop.`;
  message.dataset.status = "playing";
  playtestNote.hidden = false;
  playtestNote.querySelector("h2").textContent = `What ${attempt.model} wrote about the level`;
  playtestNote.querySelector("p").textContent = attempt.note.replace(/\*+|^#+ /gm, "");
}

function stopWatching() {
  watching = null;
  showText();
  result.hidden = false;
}

function draw(now) {
  let shown = state;
  if (watching) {
    shown = watched(now);
  } else if (slide) {
    const amount = Math.max(0, now - slide.start) / SLIDE_MS;
    if (amount < 1) {
      shown = between(slide, amount);
    } else {
      slide.done();
      slide = null;
    }
  } else if (bump) {
    shown = bumped(now);
  }
  const frame = stillness.matches ? 0 : Math.floor(now / IDLE_FRAME_MS);
  drawState(ctx, shown, sprites, { tile, frame });
  drawBurst(now);
  requestAnimationFrame(draw);
}

function animate(from, direction) {
  return new Promise((done) => {
    slide = { from, direction, start: performance.now(), done };
    setTimeout(done, SLIDE_MS * 2); // Hidden tabs get no animation frames.
  });
}

function describe() {
  if (state.status === "won") return `You won in ${state.moves} moves! Press R to play again.`;
  if (state.status === "lost") return "Wrong sheep! Undo or restart.";
  if (state.next_needed === 0) return "All the sheep are in. Walk into the pen!";
  return `The pen needs sheep ${state.next_needed}.`;
}

function showText() {
  const text = describe();
  if (message.textContent !== text) message.textContent = text;
  message.dataset.status = state.status;
  const best = attempts?.models[0]?.moves;
  moves.textContent = `Moves: ${state.moves}${best ? `, best model's winning try: ${best}` : ""}`;
  showCountdown(state);
  const sheep = state.sheep.map(([x, y, value]) => `sheep ${value} at column ${x + 1}, row ${y + 1}`);
  const [x, y] = state.players[0];
  canvas.setAttribute("aria-label", [`Carrot at column ${x + 1}, row ${y + 1}`, ...sheep].join("; "));
}

/** Every sheep the pen wants, in order: in, next or later. */
function showCountdown({ penned, next_needed: next }) {
  const wanted = [...penned, ...Array.from({ length: next }, (_, i) => next - i)];
  countdown.replaceChildren(...wanted.map((value, i) => {
    const step = i < penned.length ? "in" : i === penned.length ? "next" : "later";
    const item = Object.assign(document.createElement("li"), { textContent: value, className: step });
    item.setAttribute("aria-label", `Sheep ${value}: ${step}`);
    return item;
  }));
}

/** After a win: your moves beside the shortest solution and what each model needed. */
function showResult() {
  const won = state.status === "won";
  const opening = won && result.hidden;
  result.hidden = !won;
  if (!opening) return;
  const models = attempts?.models ?? [];
  const beaten = models.filter((entry) => state.moves < entry.moves).length;
  const perfect = attempts?.shortest && state.moves <= attempts.shortest;
  let title = "Solved!"; // The line beside the board already says in how many moves.
  if (perfect) title = `${state.moves} moves: nobody can do better!`;
  else if (beaten) title = beaten === models.length ? "You beat every model!" : `You beat ${beaten} of ${models.length} models!`;
  document.querySelector("#result-title").textContent = title;
  const rows = [{ name: "You", moves: state.moves, you: true }];
  if (attempts?.shortest) rows.push({ name: "Shortest possible", moves: attempts.shortest });
  rows.push(...models.map((entry) => ({ name: entry.model, moves: entry.moves, attempt: entry })));
  rows.sort((a, b) => a.moves - b.moves); // You are first in the list, so you win ties.
  const most = Math.max(...rows.map((row) => row.moves));
  const items = rows.map((row) => {
    const item = document.createElement("li");
    item.classList.toggle("you", Boolean(row.you));
    item.style.setProperty("--length", `${(100 * row.moves) / most}%`);
    for (const text of [row.name, row.moves]) item.append(Object.assign(document.createElement("span"), { textContent: text }));
    if (row.attempt) {
      const button = Object.assign(document.createElement("button"), { type: "button", textContent: "Watch" });
      button.setAttribute("aria-label", `Watch ${row.name}`);
      button.addEventListener("click", () => watch(row.attempt));
      item.append(button);
    }
    return item;
  });
  document.querySelector("#ranking").replaceChildren(...items);
  const tries = models.map((entry) => entry.tries);
  const note = document.querySelector("#result-note");
  note.hidden = !models.length;
  const [low, high] = [Math.min(...tries), Math.max(...tries)];
  note.textContent = `Moves in the winning try. Nobody told the models the rules, and they needed ${
    low === high ? low : `${low} to ${high}`} ${high === 1 ? "try" : "tries"}.`;
}

async function perform(name) {
  // The server counts moves even after the end. Keys still in the queue must not spoil a finished game's count.
  if (name in DELTAS && state.status !== "playing") return;
  try {
    const from = state;
    if (name === "reset") {
      state = await api("reset", {});
    } else {
      const result = await api("step", { name, player: 0 });
      state = result.state;
      const slides = result.changed && name in DELTAS && waiting === 1 && !stillness.matches;
      if (slides) await animate(from, name);
      if (!result.changed && name in DELTAS && !stillness.matches) bump = { direction: name, start: performance.now() };
      if (result.changed && name in DELTAS) react(from);
    }
    showText();
    if (state.status === "won" && !stillness.matches) setTimeout(showResult, RESULT_DELAY_MS);
    else showResult();
  } catch (error) {
    message.textContent = `The game server did not answer (${error.message}). Is it still running?`;
    message.dataset.status = "lost";
  }
}

/** Run actions one at a time, in the order they were pressed. */
function act(name) {
  playtestNote.hidden = true;
  waiting += 1;
  queue = queue.then(() => perform(name)).finally(() => (waiting -= 1));
}

/** Say whose level this is, and which sheep it wants. A file without a title line keeps the page's own. */
function introduce({ title, by }) {
  if (title) {
    document.title = `${title}, Carrot Count Sheep`;
    document.querySelector("#title").textContent = by ? `${title}, by ${by}` : title;
  }
  const order = Array.from({ length: state.countdown }, (_, i) => state.countdown - i);
  document.querySelector("#order").textContent = order.join(", ");
}

const THUMB_TILE = 48; // Far more than is shown, so that the small picture is smooth.
const DRAW_YOURS = "https://github.com/playGlutamate/cooperative_game_evals_forever/blob/main/playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md";

async function choose(id) {
  try {
    await api("level", { id });
    location.reload();
  } catch (error) {
    message.textContent = `That level could not be opened: ${error.message}`;
    message.dataset.status = "lost";
  }
}

/** A picture, a title and a name for every level in community_levels/, and a place for the reader's own. */
function showShelf(levels) {
  const cards = levels.map(({ id, title, by, state: start, playing, file, error }) => {
    if (error) {
      const draft = Object.assign(document.createElement("div"), { className: "draft" });
      const name = Object.assign(document.createElement("strong"), { textContent: file });
      draft.append(name, Object.assign(document.createElement("span"), { textContent: `Not a level yet: ${error}` }));
      return draft;
    }
    const picture = document.createElement("canvas");
    [picture.width, picture.height] = [start.grid[0].length * THUMB_TILE, start.grid.length * THUMB_TILE];
    drawState(picture.getContext("2d"), start, sprites, { tile: THUMB_TILE, frame: 0 });
    const card = Object.assign(document.createElement("button"), { type: "button" });
    const name = Object.assign(document.createElement("strong"), { textContent: title });
    card.append(picture, name, Object.assign(document.createElement("span"), { textContent: `by ${by}` }));
    if (playing) card.setAttribute("aria-current", "true");
    card.addEventListener("click", () => choose(id));
    return card;
  });
  const yours = Object.assign(document.createElement("a"), { href: DRAW_YOURS, target: "_blank", rel: "noopener" });
  yours.append(
    Object.assign(document.createElement("strong"), { textContent: "Your level here" }),
    Object.assign(document.createElement("span"), { textContent: "Draw it in a text file" }),
  );
  document.querySelector("#levels").replaceChildren(...[...cards, yours].map((card) => {
    const item = document.createElement("li");
    item.append(card);
    return item;
  }));
  document.querySelector("#shelf").hidden = false;
  const whole = levels.filter((level) => !level.error);
  const next = whole[whole.findIndex((level) => level.playing) + 1];
  const button = document.querySelector("#next");
  button.hidden = !next;
  if (next) button.onclick = () => choose(next.id);
}

function resize() {
  const [columns, rows] = [state.grid[0].length, state.grid.length];
  // Beside the text the board leaves a strip, so that the other levels show below it. Upright it gets what the text above and the buttons below leave.
  const above = stage.offsetTop - stage.parentElement.offsetTop;
  const free = innerHeight - 40 - (sideways.matches ? Math.min(110, innerHeight * 0.14) : above + document.querySelector(".buttons").offsetHeight + 20);
  const size = Math.min(MAX_TILE, (stage.clientWidth - 16) / columns, Math.max(200, free) / rows);
  tile = Math.max(1, Math.floor(size * devicePixelRatio));
  canvas.width = columns * tile;
  canvas.height = rows * tile;
  canvas.style.width = `${canvas.width / devicePixelRatio}px`;
}

function listen() {
  addEventListener("resize", resize);
  addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (watching) {
      event.preventDefault();
      stopWatching();
      return;
    }
    const name = KEYS[event.key] ?? KEYS[event.key.toLowerCase()];
    if (!name) return;
    event.preventDefault();
    if (!event.repeat || waiting === 0) act(name);
  });
  stage.addEventListener("animationend", () => stage.classList.remove("shake"));
  let finger = null; // Where a touch began, until it becomes a swipe. One swipe is one move.
  let touched = false; // Whether the last press was a finger or a pen, which pointerup handles.
  canvas.addEventListener("pointerdown", (event) => {
    touched = event.pointerType !== "mouse";
    finger = touched ? [event.clientX, event.clientY] : null;
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!finger || watching) return;
    const [dx, dy] = [event.clientX - finger[0], event.clientY - finger[1]];
    if (Math.max(Math.abs(dx), Math.abs(dy)) < SWIPE) return;
    finger = null;
    if (Math.abs(dx) > Math.abs(dy)) act(dx > 0 ? "right" : "left");
    else act(dy > 0 ? "down" : "up");
  });
  const press = (event) => {
    if (watching) {
      stopWatching();
      return;
    }
    const box = canvas.getBoundingClientRect();
    const column = Math.floor(((event.clientX - box.left) / box.width) * state.grid[0].length);
    const row = Math.floor(((event.clientY - box.top) / box.height) * state.grid.length);
    const [x, y] = state.players[0];
    const step = Object.entries(DELTAS).find(([, [dx, dy]]) => x + dx === column && y + dy === row);
    if (step) act(step[0]);
  };
  // A finger that lifts without a swipe is a tap. Browsers send no click for one made soon after a swipe.
  canvas.addEventListener("pointerup", (event) => {
    if (finger) press(event);
    finger = null;
  });
  canvas.addEventListener("pointercancel", () => (finger = null));
  canvas.addEventListener("click", (event) => touched || press(event));
  for (const [id, name] of [["#undo", "undo"], ["#restart", "reset"], ["#again", "reset"]]) {
    document.querySelector(id).addEventListener("click", () => (watching ? stopWatching() : act(name)));
  }
}

try {
  [sprites, state] = await Promise.all([loadSprites("assets/"), api("state")]);
  introduce(await api("level"));
  showText();
  resize();
  showResult();
  listen();
  requestAnimationFrame(draw);
  // The game can be played before these arrive, and without them.
  api("attempts").then((found) => { attempts = found; showText(); }).catch(() => {});
  api("levels").then(({ levels }) => showShelf(levels)).catch(() => {});
} catch (error) {
  message.textContent = `The game could not start: ${error.message}`;
}
