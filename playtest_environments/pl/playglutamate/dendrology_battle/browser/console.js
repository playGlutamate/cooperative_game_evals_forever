// The console in the page itself. It answers what game.js asks of server.py, so the page stays the same.
// Timing and the shortest press are those of live.py.
import createHost from "./gba_host.mjs";
import { gameView, isOver } from "./view.js";

const FRAME = 280896 / 16777216; // Seconds.
const PICTURE = 240 * 160 * 3;
const STATE = 0x02000000;
const HOST = 0x02000140;
const BLOCK = 0x107;
const BOOT_FRAMES = 120;
const SHORTEST_PRESS = 4; // Frames.
const LONGEST_CATCH_UP = 0.1; // Seconds. A page that was away goes on where it was.
const RESULT_FRAMES = Math.round(3 / FRAME);
const BITS = { a: 1, b: 2, select: 4, right: 16, left: 32, up: 64, down: 128 };

export class Console {
  constructor(host, rom) {
    this.host = host;
    const data = host._malloc(rom.length);
    host.HEAPU8.set(rom, data);
    this.handle = host._gba_open(data, rom.length);
    host._free(data);
    if (!this.handle) throw new Error("this is not a Game Boy Advance ROM");
    this.memory = host._malloc(PICTURE);
    // As cartridge.py: the ROM's own seed, one player.
    this.write(HOST, [...new TextEncoder().encode("HOST"), 0, 0, 0, 0, 0, 0]);
  }

  #copy(size) {
    return this.host.HEAPU8.slice(this.memory, this.memory + size);
  }

  write(address, bytes) {
    this.host.HEAPU8.set(bytes, this.memory);
    this.host._gba_write(this.handle, address, this.memory, bytes.length);
  }

  boot() {
    for (let i = 0; i < BOOT_FRAMES; i++) {
      this.run(0);
      if (new TextDecoder().decode(this.block().subarray(0, 4)) === "DNBT") return;
    }
    throw new Error("this ROM is not the battle");
  }

  run(keys) {
    this.host._gba_set_keys(this.handle, keys);
    this.host._gba_run(this.handle, 1, 1);
  }

  block() {
    this.host._gba_read(this.handle, STATE, this.memory, BLOCK);
    return this.#copy(BLOCK);
  }

  picture() {
    this.host._gba_picture(this.handle, this.memory);
    return this.#copy(PICTURE);
  }

  sound() {
    this.host._gba_sound(this.handle, this.memory);
    return this.#copy(this.host._gba_sound_ready(this.handle) * 4);
  }
}

export function pack(text, picture, sound) {
  const data = new TextEncoder().encode(text);
  const packet = new Uint8Array(12 + data.length + picture.length + sound.length);
  new Uint32Array(packet.buffer, 0, 3).set([data.length, picture.length, sound.length]);
  packet.set(data, 12);
  packet.set(picture, 12 + data.length);
  packet.set(sound, 12 + data.length + picture.length);
  return packet;
}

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
  const file = async (name) => {
    const response = await fetchFile(new URL(name, import.meta.url));
    if (!response.ok) throw new Error(`${name} did not load`);
    return new Uint8Array(await response.arrayBuffer());
  };
  const [host, rom] = await Promise.all([createHost(), file("dendrology_battle.gba")]);
  const machine = new Console(host, rom);
  machine.boot();
  return machine;
}

/** Browsers stop calling this for a hidden tab, so the battle waits for its player. */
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
    if (remaining) requestAnimationFrame(tick);
    else controller.close();
  };
  requestAnimationFrame(tick);
}

const fetchFile = globalThis.fetch.bind(globalThis);
const machine = start();
machine.catch(() => {}); // `api/watch` reports it.

globalThis.fetch = async (request, options) => {
  if (request === "api/watch") {
    const ready = await machine;
    return new Response(new ReadableStream({ start: (controller) => play(ready, controller) }));
  }
  if (request === "api/keys") {
    hold(JSON.parse(options.body).held);
    return new Response("{}");
  }
  return fetchFile(request, options);
};
