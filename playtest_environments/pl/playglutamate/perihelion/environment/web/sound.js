// Every sound is synthesised here. Nothing plays before the first launch, as browsers require.
const NOTES = [392, 440, 523.25, 587.33, 659.25, 783.99, 880, 1046.5];
let context = null, speakers = null, tape = null, on = true;

export const isOn = () => on;
export function toggle() { on = !on; }

function output() {
  if (!context) {
    context = new AudioContext();
    speakers = context.createGain();
    speakers.connect(context.destination);
  }
  return context;
}

// Everything that is played, as a stream for a video.
export function recording() {
  const audio = output();
  if (!tape) {
    tape = audio.createMediaStreamDestination();
    speakers.connect(tape);
  }
  return tape.stream;
}

function tone(frequency, length, volume, type = "sine", glide = frequency) {
  if (!on) return;
  const audio = output(), now = audio.currentTime;
  const source = audio.createOscillator(), level = audio.createGain();
  source.type = type;
  source.frequency.setValueAtTime(frequency, now);
  source.frequency.exponentialRampToValueAtTime(glide, now + length);
  level.gain.setValueAtTime(0.0001, now);
  level.gain.exponentialRampToValueAtTime(volume, now + 0.012);
  level.gain.exponentialRampToValueAtTime(0.0001, now + length);
  source.connect(level).connect(speakers);
  source.start(now);
  source.stop(now + length);
}

export function chime(order) {
  const note = NOTES[Math.min(order, NOTES.length - 1)];
  tone(note, 1.6, 0.16);
  tone(note * 2, 1.1, 0.06);
  tone(note * 3.01, 0.6, 0.03);
}

export function launch(power) {
  tone(120, 0.5, 0.14, "triangle", 260 + power * 4);
}

export function crash() {
  tone(150, 0.7, 0.3, "sawtooth", 32);
  tone(70, 0.9, 0.3, "sine", 28);
}
