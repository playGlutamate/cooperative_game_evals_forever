// Shows the stream of one battle and sends buttons back. The Python server runs the game.
import { PacketReader, stereo, toRgba } from "./packets.js";

const KEYS = {
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  w: "up", s: "down", a: "left", d: "right",
  x: "a", Enter: "a", z: "b", Backspace: "b", Shift: "select",
};
const SOUND_RATE = 32768;
const SOUND_DELAY = 0.06; // Seconds kept in hand, so a late packet makes no gap.
const RESULTS = { won: "The Eastern white pine won!", lost: "The Ginkgo won!" };

const player = Number(new URLSearchParams(location.search).get("player") ?? 0);
const $ = (selector) => document.querySelector(selector);
const context = $("#screen").getContext("2d");
const picture = context.createImageData(240, 160);

let view = null;
let lesson = "guard"; // What the player learns about ROOT now: to "guard", that it must "rest", that it is "back", or "nothing".
let backSince = 0; // The turn in which ROOT was ready again.
let audio = null;
let soundEnds = 0;

async function post(path, body) {
  const response = await fetch(`api/${path}`, { method: "POST", body: JSON.stringify(body) });
  if (!response.ok) throw new Error((await response.json()).error);
  return response;
}

function say(text) {
  if ($("#message").textContent !== text) $("#message").textContent = text;
}

/** Browsers allow sound only after a key or a click. */
function startSound() {
  audio ??= new AudioContext({ sampleRate: SOUND_RATE });
  if (audio.state === "suspended") audio.resume();
}

function playSound(bytes) {
  if (audio?.state !== "running" || bytes.length === 0) return;
  const now = audio.currentTime;
  if (soundEnds < now || soundEnds > now + 5 * SOUND_DELAY) soundEnds = now + SOUND_DELAY;
  const [left, right] = stereo(bytes);
  const buffer = audio.createBuffer(2, left.length, SOUND_RATE);
  buffer.copyToChannel(left, 0);
  buffer.copyToChannel(right, 1);
  const source = audio.createBufferSource();
  source.buffer = buffer;
  source.connect(audio.destination);
  source.start(soundEnds);
  soundEnds += buffer.duration;
}

function describe() {
  if (view.status !== "playing") return RESULTS[view.status];
  if (view.you_are === "ginkgo") return view.your_choice_is_needed ? "Choose for the Ginkgo." : "Chosen.";
  if (lesson === "guard" && !view.pine.root_ready) lesson = "rest";
  if (lesson === "rest" && view.pine.root_ready) [lesson, backSince] = ["back", view.turn];
  if (lesson === "back" && view.turn > backSince) lesson = "nothing";
  if (lesson === "rest") return "ROOT rests for one turn after you use it. Attack, and guard again next time.";
  if (lesson === "back") return "ROOT is ready again. Guard now, or attack once more.";
  const hitComes = ["HIT", "BIG HIT"].includes(view.ginkgo.announces?.kind);
  // The screen names ROOT only once the cursor is on it, so players who never look there never guard.
  if (lesson === "nothing" || !hitComes || view.menu?.name !== "commands") return "You are the Eastern white pine.";
  if (view.menu.cursor === "ROOT") return "ROOT is your guard. See the number above the Ginkgo? Press A.";
  return "Press ◀ for ROOT, your guard, and watch the number above the Ginkgo drop.";
}

let sending = Promise.resolve(); // One after another: a release must never overtake its press.
const held = new Map(); // What is held down, by key or pointer, so two ways to hold one button do not clash.
function hold(source, button) {
  startSound();
  if (held.get(source) === button) return;
  if (button) held.set(source, button);
  else held.delete(source);
  const pressed = new Set(held.values());
  for (const element of document.querySelectorAll("[data-button]")) {
    element.classList.toggle("held", pressed.has(element.dataset.button));
  }
  const body = { held: [...pressed] };
  sending = sending.then(() => post("keys", body)).catch(() => {});
}

function listenAsPine() {
  $("#pad").hidden = false;
  $("#help").classList.add("keys");
  $("#help").textContent = "Arrow keys or WASD move, X or Enter is A, Z or Backspace is B, Shift is Select.";
  addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const button = KEYS[event.key] ?? KEYS[event.key.toLowerCase()];
    // Enter on a focused button already presses that one.
    if (!button || (event.key === "Enter" && event.target.closest("button"))) return;
    event.preventDefault();
    hold(event.code, button);
  });
  addEventListener("keyup", (event) => held.has(event.code) && hold(event.code, null));
  addEventListener("blur", () => [...held.keys()].forEach((source) => hold(source, null)));
  for (const element of document.querySelectorAll("[data-button]")) {
    const source = `pointer ${element.dataset.button}`;
    element.addEventListener("pointerdown", () => hold(source, element.dataset.button));
    for (const end of ["pointerup", "pointerleave", "pointercancel"]) {
      element.addEventListener(end, () => held.has(source) && hold(source, null));
    }
    element.addEventListener("click", (event) => {
      if (event.detail !== 0) return; // A pointer did this, and it is handled above.
      hold(source, element.dataset.button);
      hold(source, null);
    });
  }
}

function listenAsGinkgo() {
  $("#choices").hidden = false;
  $("#help").textContent =
    "Both sides choose in secret. This screen stands still while the pine is choosing, so its cursor stays hidden.";
  addEventListener("pointerdown", startSound);
}

function showChoices() {
  const choices = [
    ...view.moves.map((move) => ({ choice: move.slot, text: `${move.name} (${move.sap_cost} sap)`, able: move.enough_sap })),
    { choice: 5, text: "ROOT", able: view.ginkgo.root_ready },
  ];
  $("#choices").replaceChildren(...choices.map(({ choice, text, able }) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.disabled = !able || !view.your_choice_is_needed;
    button.addEventListener("click", () => {
      startSound();
      post("choose", { choice }).catch((error) => say(error.message));
    });
    return button;
  }));
}

function show(packet) {
  if (packet.text !== show.lastText) {
    show.lastText = packet.text;
    view = JSON.parse(packet.text);
    say(describe());
    if (view.you_are === "ginkgo") showChoices();
  }
  toRgba(packet.picture, picture.data);
  context.putImageData(picture, 0, 0);
  playSound(packet.sound);
}

try {
  (player === 1 ? listenAsGinkgo : listenAsPine)();
  say("Waiting for the other player to open their page…");
  const stream = (await post("watch", { player })).body.getReader();
  const reader = new PacketReader();
  for (let part; !(part = await stream.read()).done; ) {
    for (const packet of reader.push(part.value)) show(packet);
  }
  if (view?.status === "playing") say("This battle moved to another page or tab.");
} catch (error) {
  if (!view || view.status === "playing") say(`The game stopped: ${error.message}`);
}
