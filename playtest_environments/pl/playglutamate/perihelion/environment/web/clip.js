// Records each flight as it is played, so that the last one can be saved as a video. Nothing leaves the page.
import { recording } from "./sound.js";

const TYPES = ["video/mp4;codecs=avc1.640028,mp4a.40.2", "video/webm;codecs=vp9,opus", "video/webm"];
const TYPE = globalThis.MediaRecorder && HTMLCanvasElement.prototype.captureStream
  ? TYPES.find((type) => MediaRecorder.isTypeSupported(type)) : undefined;
const TAIL_MS = 1600; // Long enough for the last ring to ring out.
const WORDS = '"Avenir Next", "Segoe UI", system-ui, sans-serif';

// The page's words are not in its canvas, so clips are drawn on one of their own.
const film = document.createElement("canvas");
film.width = 1280;
film.height = 720;
const pen = film.getContext("2d");
let recorder = null, tail = 0;

export const canRecord = TYPE !== undefined;

// Starts a clip and drops any that is unfinished. `done` gets the file once the flight and its tail are over.
export function start(done) {
  if (!canRecord) return;
  drop();
  const stream = film.captureStream(60);
  for (const track of recording().getAudioTracks()) stream.addTrack(track);
  const parts = [], mine = new MediaRecorder(stream, { mimeType: TYPE, videoBitsPerSecond: 10_000_000 });
  mine.ondataavailable = (event) => parts.push(event.data);
  mine.onstop = () => { if (recorder === mine) { recorder = null; done(new Blob(parts, { type: TYPE })); } };
  recorder = mine;
  mine.start();
}

export function frame(game, title, lines) {
  if (!recorder) return;
  if (game.height > game.width) {
    // The scene is turned for an upright screen. Clips are always wide.
    pen.setTransform(0, 1, -1, 0, film.width, 0);
    pen.drawImage(game, 0, 0, film.height, film.width);
    pen.setTransform(1, 0, 0, 1, 0, 0);
  } else {
    pen.drawImage(game, 0, 0, film.width, film.height);
  }
  pen.fillStyle = "#e2e8ff";
  pen.font = `500 32px ${WORDS}`;
  pen.textAlign = "left";
  pen.fillText(title, 32, 52);
  pen.textAlign = "right";
  pen.fillText(lines[0], film.width - 32, film.height - 58);
  pen.fillStyle = "#a2acd4";
  pen.font = `400 19px ${WORDS}`;
  pen.fillText(lines[1], film.width - 32, film.height - 30);
  pen.textAlign = "left";
  pen.fillText("github.com/playGlutamate/cooperative_game_evals_forever", 32, film.height - 30);
}

export function finish() {
  const mine = recorder;
  if (mine) tail = setTimeout(() => mine.stop(), TAIL_MS);
}

export function drop() {
  clearTimeout(tail);
  const mine = recorder;
  recorder = null;
  if (mine && mine.state !== "inactive") mine.stop();
}

export function save(clip, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(clip);
  link.download = `${name}.${clip.type.startsWith("video/mp4") ? "mp4" : "webm"}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
