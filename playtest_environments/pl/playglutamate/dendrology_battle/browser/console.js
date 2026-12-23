// Answers in the page itself what game.js asks of server.py, so the page stays the same. Runs before game.js.
// Timing and the shortest press are those of live.py.
import createHost from "./gba_host.mjs";
import { FRAME, Machine, pack } from "./machine.js";
import { gameView, isOver } from "./view.js";

const SHORTEST_PRESS = 4; // Frames.
const LONGEST_CATCH_UP = 0.1; // Seconds. A page that was away goes on where it was.
const RESULT_FRAMES = Math.round(3 / FRAME);
const PATIENCE = 600; // Milliseconds before the bar says that something loads.
const BITS = { a: 1, b: 2, select: 4, right: 16, left: 32, up: 64, down: 128 };

const seed = Number(new URLSearchParams(location.search).get("seed")) >>> 0;
const network = window.fetch.bind(window);

let held = 0;
const lasting = new Map(); // A click can be shorter than a frame, and the game must see it all the same.

function hold(names) {
  const keys = names.reduce((all, name) => all | BITS[name], 0);
  for (const bit of Object.values(BITS)) if (keys & ~held & bit) lasting.set(bit, SHORTEST_PRESS);
  held = keys;
}

function heldNow() {
  let keys = held;
  for (const [bit, left] of lasting) {
    keys |= bit;
    if (left > 1) lasting.set(bit, left - 1);
    else lasting.delete(bit);
  }
  return keys;
}

async function start() {
  const rom = network(new URL("dendrology_battle.gba", import.meta.url)).then((response) => {
    if (!response.ok) throw new Error("the game did not load");
    return response.arrayBuffer();
  });
  const [host, data] = await Promise.all([createHost(), rom]);
  const machine = new Machine(host, new Uint8Array(data), seed);
  machine.boot();
  return machine;
}

/** Browsers stop calling `tick` in a hidden tab, so the battle waits for its player. */
function play(machine, controller) {
  let due = performance.now() / 1000;
  let remaining = RESULT_FRAMES;
  const tick = () => {
    const now = performance.now() / 1000;
    due = Math.max(due, now - LONGEST_CATCH_UP);
    for (; due <= now && remaining; due += FRAME) {
      machine.run(heldNow());
      const block = machine.block();
      controller.enqueue(pack(JSON.stringify(gameView(block)), machine.picture(), machine.sound()));
      if (isOver(block)) remaining--;
    }
    if (remaining) return requestAnimationFrame(tick);
    controller.close();
    offerAnother();
  };
  requestAnimationFrame(tick);
}

function offerAnother() {
  const again = Object.assign(document.createElement("button"), {
    type: "button", className: "again", textContent: "Play again",
  });
  again.onclick = () => {
    location.search = `?seed=${crypto.getRandomValues(new Uint32Array(1))[0]}`;
  };
  document.querySelector(".console").append(again);
  again.focus();
}

/** On the site a bar above the game says what loads. Elsewhere there is none. */
function tellBar(words, broken = false) {
  let bar;
  try {
    bar = ["loading", "invitation"].map((id) => parent.document.getElementById(id));
  } catch {
    return; // Another site shows this page in a frame.
  }
  const [note, invitation] = bar;
  if (!note) return;
  note.hidden = !words;
  if (invitation) invitation.hidden = Boolean(words);
  note.textContent = words;
  if (!broken) return;
  const again = Object.assign(note.ownerDocument.createElement("button"), { type: "button", textContent: "Try again" });
  again.onclick = () => location.reload();
  note.append(again);
}

const slow = setTimeout(() => tellBar("Loading the battle…"), PATIENCE);
const machine = start();
machine.then(
  () => (clearTimeout(slow), tellBar("")),
  (error) => (clearTimeout(slow), tellBar(`The game could not start (${error.message}).`, true)),
);

window.fetch = async (request, options) => {
  if (request === "api/watch") {
    // game.js has just said that it waits for another player, but there is none here.
    document.querySelector("#message").textContent = "Loading the battle…";
    const ready = await machine;
    return new Response(new ReadableStream({ start: (controller) => play(ready, controller) }));
  }
  if (request === "api/keys") {
    hold(JSON.parse(options.body).held);
    return new Response("{}");
  }
  return network(request, options);
};
