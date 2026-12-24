"use strict";
// Decides what this page is: a live game, a packed film, or a player waiting for a file.

async function begin(load) {
  try {
    const film = await load();
    $("empty").hidden = true;
    const player = film.partner ? new Duo(film) : new Player(film);
    window.deeproot = player;
    if (options.has("bare")) document.body.classList.add("idle");
    if (options.has("at")) { $("opening").hidden = true; player.seek(Number(options.get("at"))); player.draw(); }
    if (!options.has("still")) { player.run(); if (options.has("play")) player.play(true); }
    document.documentElement.dataset.ready = "yes";
  } catch (error) {
    $("empty").hidden = false; $("opening").hidden = true;
    $("problem").textContent = error.message;
    console.error(error);
  }
}

async function beginLive() {
  try {
    $("opening").hidden = true;
    const player = new (globalThis.Island ?? Live)(await (await fetch("/api/state")).json());
    window.deeproot = player;
    player.run();
    document.documentElement.dataset.ready = "yes";
  } catch (error) {
    const glass = document.createElement("canvas").getContext("webgl2");
    $("empty").replaceChildren(Object.assign(document.createElement("h1"), { textContent: glass ? "The game did not start" : "This game needs WebGL 2" }),
      Object.assign(document.createElement("p"), { role: "alert", textContent: glass ? error.message : "Deeproot draws its world in 3D with it, and this browser does not offer it or has it turned off. Another browser may have it." }));
    $("empty").hidden = false;
    console.error(error);
  }
}

const packed = $("film");
if ($("live")) beginLive();
else if ($("pairs")) begin(chosenPair).then(offerPairs);
else if (attempt) begin(async () => {
  const film = await unpackFilm(packed.textContent);
  film.json.by = attempt.who;
  film.json.ending = [attempt.task.replaceAll("_", " "), attempt.passed ? "Passed" : "Not passed", attempt.summary];
  return film;
}).then(() => window.deeproot && besideTheFilm(window.deeproot));
else if (packed) begin(() => unpackFilm(packed.textContent));
else {
  $("empty").hidden = false; $("opening").hidden = true;
  const open = async (file) => file && begin(async () => readFilmBytes(new Uint8Array(await file.arrayBuffer())));
  $("file").addEventListener("change", (e) => open(e.target.files[0]));
  addEventListener("dragover", (e) => e.preventDefault());
  addEventListener("drop", (e) => { e.preventDefault(); if (packed || window.deeproot) return; open(e.dataTransfer.files[0]); });
}
