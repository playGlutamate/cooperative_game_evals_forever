// Reads the packets of live.py: three little-endian lengths, then JSON, an RGB picture and 16-bit stereo sound.
const HEADER = 12;

/** Turns network pieces of any size back into whole packets. */
export class PacketReader {
  #rest = new Uint8Array(0);

  push(piece) {
    const data = new Uint8Array(this.#rest.length + piece.length);
    data.set(this.#rest);
    data.set(piece, this.#rest.length);
    const packets = [];
    let at = 0;
    while (data.length - at >= HEADER) {
      const lengths = new DataView(data.buffer, at, HEADER);
      const [text, picture, sound] = [0, 4, 8].map((offset) => lengths.getUint32(offset, true));
      const start = at + HEADER;
      const end = start + text + picture + sound;
      if (data.length < end) break;
      packets.push({
        text: new TextDecoder().decode(data.subarray(start, start + text)),
        picture: data.subarray(start + text, start + text + picture),
        sound: data.subarray(start + text + picture, end),
      });
      at = end;
    }
    this.#rest = data.slice(at);
    return packets;
  }
}

export function toRgba(rgb, rgba) {
  for (let from = 0, to = 0; from < rgb.length; ) {
    rgba[to++] = rgb[from++];
    rgba[to++] = rgb[from++];
    rgba[to++] = rgb[from++];
    rgba[to++] = 255;
  }
}

/** Two lists of numbers from -1 to 1, left and right. */
export function stereo(bytes) {
  const samples = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
  const channel = (offset) =>
    Float32Array.from({ length: bytes.length / 4 }, (_, i) => samples.getInt16(i * 4 + offset, true) / 32768);
  return [channel(0), channel(2)];
}
