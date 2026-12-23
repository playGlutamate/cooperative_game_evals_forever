// One console with the battle in it, as emulator.py and cartridge.py have it. `host` is the module that build.sh makes.
export const FRAME = 280896 / 16777216; // Seconds.
const PICTURE = 240 * 160 * 3;
const STATE = 0x02000000;
const HOST = 0x02000140;
const BLOCK = 0x107;
const BOOT_FRAMES = 120;

export class Machine {
  /** Seed 0 is the ROM's own, and every other one is another battle. */
  constructor(host, rom, seed = 0) {
    this.host = host;
    const data = host._malloc(rom.length);
    host.HEAPU8.set(rom, data);
    this.handle = host._gba_open(data, rom.length);
    host._free(data);
    if (!this.handle) throw new Error("this is not a Game Boy Advance ROM");
    this.memory = host._malloc(PICTURE);
    const bytes = [0, 8, 16, 24].map((shift) => (seed >>> shift) & 255);
    this.write(HOST, [...new TextEncoder().encode("HOST"), ...bytes, 0, 0]); // One player.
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

/** What live.py sends for one frame. */
export function pack(text, picture, sound) {
  const data = new TextEncoder().encode(text);
  const packet = new Uint8Array(12 + data.length + picture.length + sound.length);
  new Uint32Array(packet.buffer, 0, 3).set([data.length, picture.length, sound.length]);
  packet.set(data, 12);
  packet.set(picture, 12 + data.length);
  packet.set(sound, 12 + data.length + picture.length);
  return packet;
}
