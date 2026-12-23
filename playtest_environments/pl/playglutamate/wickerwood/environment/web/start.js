"use strict";
// Decides what this page is: a game to play, or a recorded walk to watch.

function dress() { $("patterns").innerHTML = patterns(); $("title").innerHTML = title(); }

async function begin() {
  dress();
  try { [book, now] = await Promise.all([ask("/api/book"), ask("/api/view")]); } catch (error) { tell(error.message); return; }
  $("rules-open").addEventListener("click", () => {
    const fresh = el("button", { type: "button", textContent: "Start another wood" });
    fresh.addEventListener("click", () => { $("book").close(); again(); });
    openBook("How to walk", el("p", { textContent: "In a fight: 1 to 9 pick a card and then a foe, E ends the turn. Elsewhere 1 to 9 pick from the list." }), el("pre", { textContent: book.rules }), fresh);
  });
  addEventListener("keydown", keys);
  addEventListener("resize", () => { if (now.phase === "map" && !busy) draw(); });
  draw();
  document.documentElement.dataset.ready = "yes";
}

async function beginWalk() {
  dress();
  try {
    book = JSON.parse($("book-data").textContent);
    const film = await unpackWalk($("walk").textContent);
    watching = new Walk(film, $("walk").dataset.note);
    if ($("walk").dataset.embedded !== undefined) { document.body.classList.add("embedded"); obey(watching); return; }
    watching.go(Number(new URLSearchParams(location.search).get("at") ?? 0));
  } catch (error) { tell(error.message); console.error(error); return; }
  $("rules-open").addEventListener("click", () => openBook("The rules", el("pre", { textContent: book.rules })));
  addEventListener("resize", () => { if (now.phase === "map" && !busy) draw(); });
  document.documentElement.dataset.ready = "yes";
}

if ($("walk")) beginWalk(); else begin();
