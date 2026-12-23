"use strict";
// Two recorded pairs in the same world, one film after the other, and how often each kind of pair wins.
// `pair_page.py` puts the films and the numbers into the page.

const pairs = $("pairs") && JSON.parse($("pairs").textContent);
const wanted = pairs?.runs.find((run) => `#${run.key}` === location.hash);
const shown = wanted ?? pairs?.runs[0];

async function chosenPair() {
  const film = await unpackFilm($(`film-${shown.key}`).textContent);
  film.json.by = shown.title;
  return film;
}

// A fresh page for the other film, because a browser keeps only a few 3D pictures alive at once.
function watchPair(run) {
  if (run === shown && window.deeproot) { document.body.classList.remove("choosing"); return window.deeproot.play(true); }
  location.hash = run.key;
  location.reload();
}

function offerPairs() {
  const make = (tag, text = "", ...children) => { const node = document.createElement(tag); node.textContent = text; node.append(...children); return node; };
  const other = pairs.runs.find((run) => run !== shown);
  $("other").hidden = false;
  $("other").textContent = "Other pair";
  $("other").title = `${other.title}: ${other.about}`;
  $("other").addEventListener("click", () => watchPair(other));
  if (!window.deeproot) return;
  if (wanted) return window.deeproot.play(true);

  const choice = make("div"), runs = make("div"), table = make("table"), [from, to] = pairs.seeds;
  choice.id = "choice"; runs.className = "runs";
  for (const run of pairs.runs) {
    const button = make("button", "", make("strong", run.title), make("span", run.about), make("small", `In this world: ${run.status} after ${run.steps.toLocaleString("en")} steps`));
    button.addEventListener("click", () => watchPair(run));
    runs.append(button);
  }
  table.append(make("caption", `Worlds won out of ${pairs.games}, all trained with the same budget`), ...pairs.kinds.map(({ title, wins }) => {
    const bar = make("i"), count = make("td", String(wins)), name = make("th", title);
    bar.style.width = `${(wins / pairs.games) * 100}%`; count.className = "wins"; name.scope = "row";
    return make("tr", "", name, count, make("td", "", bar));
  }));
  choice.append(make("h1", "Two bots, one worm"),
    make("p", "The worm's shell opens only while one bot holds the glowing root, and only to the other bot's sword. If both grab the root at once, both are thrown off."),
    runs, table, make("p", `Both films show world ${pairs.seed}, chosen before either pair had played it. The ${pairs.games} worlds are others, seeds ${from} to ${to}. Even the pair that talks wins only a little more than half of them.`));
  $("opening").prepend(choice);
  document.body.classList.add("choosing");
}
