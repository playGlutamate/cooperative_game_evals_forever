"use strict";
// Saves the life on the page as a video, both worms side by side. Nothing leaves the page. As Perihelion does it, in its clip.js.

const Clip = (() => {
  const TYPES = ["video/mp4;codecs=avc1.640028", "video/webm;codecs=vp9", "video/webm"], WIDE = 1280, HIGH = 720, SECONDS = 11, END = 1.6;
  const type = globalThis.MediaRecorder && HTMLCanvasElement.prototype.captureStream ? TYPES.find((one) => MediaRecorder.isTypeSupported(one)) : undefined;
  const FONT = 'ui-rounded, "SF Pro Rounded", "Nunito", system-ui, sans-serif';

  function frame(pen, burrows, { lives, title, names }, at, dt, time) {
    pen.fillStyle = "#16122b"; pen.fillRect(0, 0, WIDE, HIGH); pen.fillStyle = "#fff7ec"; pen.font = `800 38px ${FONT}`; pen.fillText(title, 24, 56, WIDE - 48);
    burrows.forEach((burrow, n) => {
      const { eaten } = burrow.draw(at, dt, time), x = 24 + n * 634; pen.drawImage(burrow.canvas, x, 84); pen.fillStyle = n ? "#1fa37a" : "#8f86e0"; pen.fillRect(x, 564, 598, 6);
      pen.fillStyle = "#fff7ec"; pen.font = `800 30px ${FONT}`; pen.fillText(names[n], x, 612); pen.textAlign = "right"; pen.fillStyle = eaten ? "#c5f56d" : "#cfc6dc"; pen.fillText(eaten === 1 ? "1 bite" : `${eaten} bites`, x + 598, 612); pen.textAlign = "left";
    });
    pen.fillStyle = "#cfc6dc"; pen.font = `500 20px ${FONT}`; pen.fillText(`One life, the same start for both. Step ${Math.floor(at)} of ${lives[0].steps.length}`, 24, 656); pen.fillText("github.com/playGlutamate/cooperative_game_evals_forever", 24, 688);
  }

  // Plays the whole life once, faster than on the page, and gives the video.
  async function record(what) {
    const film = Object.assign(document.createElement("canvas"), { width: WIDE, height: HIGH }), pen = film.getContext("2d"), last = what.lives[0].steps.length - 1;
    const burrows = what.lives.map((life) => { const burrow = new Worm.Burrow(Object.assign(document.createElement("canvas"), { width: 598, height: 480 }), { scale: 36, fixed: true }); burrow.show(life); return burrow; });
    frame(pen, burrows, what, 0, 0, 0);
    const parts = [], recorder = new MediaRecorder(film.captureStream(30), { mimeType: type, videoBitsPerSecond: 8_000_000 }), ended = new Promise((done) => { recorder.onstop = done; });
    recorder.ondataavailable = (event) => parts.push(event.data); recorder.start();
    await new Promise((done) => {
      const begin = performance.now(); let before = begin;
      // A timer and not the next picture of the screen, because that stops when the page is not looked at.
      const timer = setInterval(() => { const now = performance.now(), time = (now - begin) / 1000; frame(pen, burrows, what, Math.min(last, (time / SECONDS) * last), (now - before) / 1000, time); before = now; what.tell(Math.min(1, time / (SECONDS + END))); if (time > SECONDS + END) { clearInterval(timer); done(); } }, 33);
    });
    recorder.stop(); await ended;
    return new Blob(parts, { type });
  }

  function save(video, name) { const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(video), download: `${name}.${video.type.startsWith("video/mp4") ? "mp4" : "webm"}` }); link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 10_000); }
  return { possible: type !== undefined, record, save };
})();
