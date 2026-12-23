"use strict";
// The photo, the view from the answered place, drawn now by the game's own player, and a map with both.

const EYE = 1.6, FOV = (55 * Math.PI) / 180, SCALE = 14, MARGIN = 28;

// Only the world: no film, no clock and no controls.
class Lens extends Player {
  direct() { this.timeline = new Timeline(this.film, true); }
  labels() {}
  input() {}
}

let lens, trouble = "";
const view = el("canvas", { ariaLabel: "The view from the place that was answered" });
try { lens = new Lens(new Film(told.film), { canvas: view }); lens.renderer.setQuality({ scale: 1, shadow: 2048, shadowEvery: 1 }); } catch (error) { trouble = error.message; }

const judged = told.photos.map((photo) => {
  const { given, true: truth } = photo;
  if (!given) return { ...photo, right: false };
  const away = Math.hypot(given.x - truth.x, given.z - truth.z), turned = Math.abs(((((given.facing - truth.facing + 180) % 360) + 360) % 360) - 180);
  return { ...photo, away, turned, right: away <= 1.5 && turned <= 10 };
});

function mapWith({ given, true: truth }) {
  const canvas = el("canvas", { ariaLabel: "The map with the true place and the answered one" }), image = new Image();
  image.onload = () => {
    const zoom = 2, g = canvas.getContext("2d");
    canvas.width = image.naturalWidth * zoom; canvas.height = image.naturalHeight * zoom; g.scale(zoom, zoom);
    g.imageSmoothingEnabled = false; g.drawImage(image, 0, 0);
    const at = ({ x, z }) => [MARGIN + (x + 0.5) * SCALE, MARGIN + (z + 0.5) * SCALE];
    const mark = (spot, colour, name, below) => {
      const [x, y] = at(spot), a = (spot.facing * Math.PI) / 180, half = Math.atan(Math.tan(FOV / 2) * 1.6);
      g.beginPath(); g.moveTo(x, y); g.arc(x, y, 90, a - half - Math.PI / 2, a + half - Math.PI / 2); g.closePath();
      g.fillStyle = `${colour}55`; g.fill(); g.lineWidth = 2; g.strokeStyle = colour; g.stroke();
      g.beginPath(); g.arc(x, y, 9, 0, 7); g.fillStyle = colour; g.fill(); g.strokeStyle = "#0d0b1a"; g.stroke();
      g.font = "800 26px system-ui"; g.textAlign = x > 760 ? "right" : "left"; g.lineWidth = 5; const ty = y + (below ? 32 : -14); g.strokeText(name, x + (x > 760 ? -10 : 10), ty); g.fillText(name, x + (x > 760 ? -10 : 10), ty);
    };
    if (given && Math.abs(given.x) < 200 && Math.abs(given.z) < 200) mark(given, "#ffcf70", "answer", given.z >= truth.z);
    mark(truth, "#9fdc6a", "true", given && given.z < truth.z);
  };
  image.src = told.map;
  return canvas;
}

function showPhoto(n) {
  const { photo, given, true: truth, away, turned } = judged[n];
  const left = el("figure", {}, el("img", { src: photo, alt: "The photo" }), el("figcaption", { textContent: `The photo. True place: x ${truth.x}, z ${truth.z}, facing ${truth.facing}` }));
  const inside = given && given.x >= 0 && given.x < 64 && given.z >= 0 && given.z < 64;
  let right;
  if (inside && lens) {
    const x = Math.floor(given.x), z = Math.floor(given.z);
    lens.photo({ eye: [given.x + 0.5, told.ground[z * 64 + x] + EYE, given.z + 0.5], yaw: given.facing, fov: FOV, day: truth.hour / 24 }, 1280, 800);
    // A copy, because the picture of a WebGL canvas is gone after the next frame.
    const copy = el("canvas", { width: 1280, height: 800 }); copy.getContext("2d").drawImage(view, 0, 0);
    right = el("figure", {}, copy, el("figcaption", { textContent: `The view from the answer: x ${given.x}, z ${given.z}, facing ${given.facing}` }));
  } else right = el("div", { className: "none", textContent: !given ? "No answer for this photo." : !inside ? `The answer lies outside the world: x ${given.x}, z ${given.z}.` : `This browser cannot draw the view: ${trouble}` });
  const how = !given ? "" : `${away.toFixed(1)} blocks away and ${Math.round(turned)}° turned. A photo is found within 1.5 blocks and 10°.`;
  return [el("div", { className: "two" }, left, right), el("p", { className: judged[n].right ? "yes" : "no", textContent: how }), el("div", { className: "two" }, el("figure", {}, mapWith(judged[n])))];
}

answerPage("Twelve photos from a world of blocks. The attempt had to say where the camera stood and which way it looked. The view from its answer is drawn here from the same world, at the same hour.",
  judged.map(({ name, given, right, away, turned }) => ({ name: name.replace("photo_0", "Photo ").replace("photo_", "Photo "), right, note: given ? `${away.toFixed(1)} blocks, ${Math.round(turned)}°` : "no answer" })), showPhoto);
