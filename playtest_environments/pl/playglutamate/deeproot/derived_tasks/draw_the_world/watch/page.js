"use strict";
// The painter's picture beside the right one, and where they differ by more than the grader allows.

const NEAR = 3, GOOD = 0.98;
const percent = (share) => `${(Math.floor(share * 1000) / 10).toFixed(1)}%`; // never rounded up to the mark

const pixels = async (src, wide, high) => {
  const image = new Image(); image.src = src; await image.decode();
  const canvas = el("canvas", { width: wide ?? image.naturalWidth, height: high ?? image.naturalHeight }), g = canvas.getContext("2d", { willReadFrequently: true });
  g.imageSmoothingEnabled = false; g.drawImage(image, 0, 0, canvas.width, canvas.height);
  return { canvas, small: image.naturalWidth < canvas.width, data: g.getImageData(0, 0, canvas.width, canvas.height) };
};

function showPicture(n) {
  const { given, true: truth, share } = told.pictures[n];
  const right = el("figure", {}, el("img", { className: "sharp", src: truth, alt: "The right picture" }), el("figcaption", { textContent: "The right picture" }));
  if (!given) return el("div", { className: "two" }, el("div", { className: "none", textContent: "The painter gave no picture here." }), right);
  const drawn = el("figure", {}, el("img", { className: "sharp", src: given, alt: "The picture that was drawn" }), el("figcaption", { textContent: `What the painter drew: ${percent(share)} of the pixels are right` }));
  const spots = el("canvas", { className: "sharp" }), words = el("figcaption"), wrong = el("figure", {}, spots, words);
  (async () => {
    const a = await pixels(truth), b = await pixels(given, a.canvas.width, a.canvas.height), out = new ImageData(a.canvas.width, a.canvas.height);
    for (let i = 0; i < out.data.length; i += 4) {
      const off = Math.max(...[0, 1, 2].map((k) => Math.abs(a.data.data[i + k] - b.data.data[i + k]))), dim = (a.data.data[i] + a.data.data[i + 1] + a.data.data[i + 2]) / 9;
      out.data.set(off > NEAR ? [255, 96, 80, 255] : [dim, dim, dim * 1.2, 255], i);
    }
    spots.width = out.width; spots.height = out.height; spots.getContext("2d").putImageData(out, 0, 0);
    words.textContent = `Red: wrong pixels, more than ${NEAR} away in red, green or blue${b.small ? ". This picture was kept at half its size, so the red is only roughly in place" : ""}`;
  })();
  return el("div", { className: "two" }, drawn, right, wrong);
}

answerPage(`The attempt wrote a program that draws worlds of blocks by an exact rule. A picture counts when ${GOOD * 100}% of its pixels are right.`,
  told.pictures.map(({ share }, n) => ({ name: `Picture ${n + 1}`, right: share >= GOOD, note: percent(share) })), showPicture);
