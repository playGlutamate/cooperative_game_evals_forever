// Every sound in HUSH, made in the browser from oscillators and noise. There are no sound files.

let audio = null; // Made on the first click: browsers allow no sound before that.
let out = null;
let hall = null;
let muted = false;
let hiss = null;

/** Call from a click or a key press. */
export function wake() {
  if (audio) {
    if (audio.state === "suspended") audio.resume();
    return;
  }
  const Context = window.AudioContext ?? window.webkitAudioContext;
  if (!Context) return;
  audio = new Context();
  out = audio.createGain();
  out.gain.value = muted ? 0 : 0.7;
  const limit = audio.createDynamicsCompressor();
  out.connect(limit).connect(audio.destination);
  hiss = audio.createBuffer(1, audio.sampleRate * 2, audio.sampleRate);
  const samples = hiss.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  // The cave: a long, dark echo.
  const echo = audio.createBuffer(2, audio.sampleRate * 3, audio.sampleRate);
  for (const side of [0, 1]) {
    const data = echo.getChannelData(side);
    for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 4;
  }
  hall = audio.createConvolver();
  hall.buffer = echo;
  const dark = audio.createBiquadFilter();
  dark.frequency.value = 1400;
  hall.connect(dark).connect(out);
  drone();
}

export function mute(value) {
  muted = value;
  if (out) out.gain.setTargetAtTime(muted ? 0 : 0.7, audio.currentTime, 0.05);
}

/** The water itself: two low tones that beat against each other, always there and hardly noticed. */
function drone() {
  for (const pitch of [41, 41.6]) {
    const tone = audio.createOscillator();
    const level = audio.createGain();
    tone.frequency.value = pitch;
    level.gain.value = 0.025;
    tone.connect(level).connect(out);
    tone.start();
  }
}

/** A level that rises, falls and frees itself. `side` runs from -1, left, to 1, right. */
function voice(at, length, loud, { attack = 0.01, side = 0, wet = 0.5 } = {}) {
  const level = audio.createGain();
  level.gain.setValueAtTime(0.0001, at);
  level.gain.exponentialRampToValueAtTime(loud, at + attack);
  level.gain.exponentialRampToValueAtTime(0.0001, at + length);
  const place = audio.createStereoPanner();
  place.pan.value = Math.max(-1, Math.min(1, side));
  const far = audio.createGain();
  far.gain.value = wet;
  level.connect(place);
  place.connect(out);
  place.connect(far).connect(hall);
  return level;
}

function tone(type, from, to, at, length, loud, options) {
  const source = audio.createOscillator();
  source.type = type;
  source.frequency.setValueAtTime(from, at);
  source.frequency.exponentialRampToValueAtTime(to, at + length);
  source.connect(voice(at, length, loud, options));
  source.start(at);
  source.stop(at + length);
}

function noise(pitch, sharp, at, length, loud, options) {
  const source = audio.createBufferSource();
  source.buffer = hiss;
  source.loop = true;
  const band = audio.createBiquadFilter();
  band.type = "bandpass";
  band.frequency.value = pitch;
  band.Q.value = sharp;
  // A narrow band lets little through, so it gets more to work with.
  source.connect(band).connect(voice(at, length, loud * 1.6 * Math.sqrt((sharp * 1000) / pitch), options));
  source.start(at);
  source.stop(at + length);
}

const SOUNDS = {
  ping: (at, side) => {
    tone("sine", 1180, 1120, at, 1.5, 0.32, { side, wet: 1.4 });
    tone("sine", 2360, 2240, at, 0.5, 0.06, { side, wet: 1 });
  },
  engine: (at, side, { steps = 2 } = {}) => {
    for (let i = 0; i < steps * 2; i++) noise(130, 1.2, at + i * 0.13, 0.12, 0.35, { side, wet: 0.3 });
    tone("sawtooth", 46, 52, at, steps * 0.26, 0.07, { attack: 0.08, side, wet: 0.2 });
  },
  decoy: (at, side) => {
    for (let i = 0; i < 7; i++) tone("square", 620 + (i % 2) * 210, 600, at + i * 0.09, 0.08, 0.16, { side, wet: 0.9 });
  },
  vent: (at, side) => {
    for (const pitch of [90, 240, 700]) noise(pitch, 0.9, at, 1.9, 0.7, { attack: 0.35, side, wet: 1.2 });
    tone("sawtooth", 34, 58, at, 1.8, 0.22, { attack: 0.4, side, wet: 1 });
  },
  winch: (at, side) => {
    tone("sawtooth", 210, 640, at, 0.75, 0.2, { attack: 0.1, side, wet: 1 });
    noise(2100, 9, at, 0.75, 0.6, { attack: 0.1, side, wet: 1 });
  },
  bump: (at, side) => {
    tone("sine", 110, 38, at, 0.5, 0.7, { side });
    noise(420, 0.8, at, 0.3, 0.5, { side });
  },
  wakes: (at, side) => {
    tone("sawtooth", 62, 38, at, 2.6, 0.2, { attack: 0.7, side, wet: 1.6 });
    tone("sine", 93, 55, at, 2.6, 0.3, { attack: 0.9, side, wet: 1.6 });
  },
  bite: (at, side) => {
    for (const pitch of [300, 900, 2600]) noise(pitch, 1.5, at, 0.7, 1.2, { side });
    tone("sawtooth", 150, 30, at, 0.9, 0.5, { side, wet: 0.8 });
  },
  breath: (at, side, { loud = 1 } = {}) => {
    noise(170, 1.6, at, 1.1, 0.35 * loud, { attack: 0.5, side, wet: 0.7 });
    noise(120, 1.6, at + 1.2, 1.3, 0.28 * loud, { attack: 0.4, side, wet: 0.7 });
  },
  heart: (at, side, { loud = 1 } = {}) => {
    // The triangles carry overtones, for speakers too small to play the thump itself.
    tone("sine", 66, 40, at, 0.16, 0.6 * loud, { wet: 0.1 });
    tone("triangle", 120, 60, at, 0.12, 0.3 * loud, { wet: 0.1 });
    tone("sine", 58, 36, at + 0.2, 0.2, 0.45 * loud, { wet: 0.1 });
    tone("triangle", 105, 55, at + 0.2, 0.14, 0.2 * loud, { wet: 0.1 });
  },
  escape: (at) => {
    [220, 277, 330, 440].forEach((pitch, i) =>
      tone("triangle", pitch, pitch, at + i * 0.16, 2.4 - i * 0.16, 0.14, { attack: 0.05, wet: 1 }));
  },
  lost: (at) => tone("sine", 82, 31, at, 3, 0.6, { attack: 0.05, wet: 1.2 }),
};

/** Plays a sound `delay` seconds from now. */
export function play(name, { delay = 0, side = 0, ...options } = {}) {
  if (audio && !muted) SOUNDS[name](audio.currentTime + delay + 0.01, side, options);
}
