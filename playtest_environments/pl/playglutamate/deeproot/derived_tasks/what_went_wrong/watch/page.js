"use strict";
// Each run as two rows of pictures. The numbers under a given picture say where it belongs.

const style = document.createElement("style");
style.textContent = `.row { display: grid; grid-template-columns: repeat(7, 1fr); gap: 8px; margin: 0 0 18px; padding: 0; list-style: none; }
.row li { position: relative; font-size: 14px; text-align: center; } .row img { border: 3px solid transparent; } .row .ok img { border-color: var(--yes); } .row .off img { border-color: var(--no); }
.row b { display: block; margin-top: 3px; } .row .letter { position: absolute; left: 8px; top: 6px; padding: 0 7px; border-radius: 5px; background: #0d0b1acc; font-weight: 800; }
.row button { display: contents; } .big { max-width: 900px; margin-top: 6px; } .big img { border: 0; }
@media (max-width: 760px) { .row { grid-template-columns: repeat(7, 42vw); overflow-x: auto; } }`;
document.head.append(style);

// How many pairs of pictures are the wrong way round, as the grader counts them. Null if this is no order of all seven.
function wrongPairs(order, truth) {
  if ([...order].sort().join() !== [...truth].sort().join()) return null;
  let wrong = 0;
  for (let i = 0; i < truth.length; i++) for (let k = i + 1; k < truth.length; k++) wrong += order.indexOf(truth[i]) > order.indexOf(truth[k]);
  return wrong;
}

const judged = told.runs.map((run) => {
  const { given, true: truth } = run, wrong = given && wrongPairs(given.order, truth.order), ending = given?.ended_by === truth.ended_by;
  return { ...run, wrong, ending, right: ending && wrong !== null && wrong <= 1 };
});

function showRun(n) {
  const { given, true: truth, pictures, wrong, ending } = judged[n], big = el("figure", { className: "big", hidden: true });
  const row = (letters, note) => el("ol", { className: "row" }, ...letters.map((letter, k) => {
    const [state, words] = note(letter, k), image = el("img", { src: pictures[letter], alt: `Picture ${letter}` }), button = el("button", { type: "button", title: "Show it large" }, image);
    button.addEventListener("click", () => { big.hidden = false; big.replaceChildren(el("img", { src: pictures[letter], alt: "" }), el("figcaption", { textContent: `Picture ${letter}, number ${truth.order.indexOf(letter) + 1} of the run` })); big.scrollIntoView({ block: "nearest" }); });
    return el("li", { className: state }, button, el("span", { className: "letter", textContent: letter }), el("b", { textContent: words }));
  }));
  const parts = [];
  if (!given) parts.push(el("p", { className: "no", textContent: "No answer for this run." }));
  else {
    parts.push(el("h2", {}, "The order given. Ended by: ", el("span", { className: ending ? "yes" : "no", textContent: given.ended_by || "nothing" })));
    if (wrong === null) parts.push(el("p", { className: "no", textContent: `“${given.order}” does not have each of the seven letters once, so the order counts for nothing.` }));
    else parts.push(row([...given.order], (letter, k) => { const at = truth.order.indexOf(letter); return at === k ? ["ok", "right place"] : ["off", `belongs at ${at + 1}`]; }), el("p", { textContent: `${wrong} of 21 pairs are the wrong way round. One is allowed.` }));
  }
  parts.push(el("h2", {}, "The true order. Ended by: ", truth.ended_by), row([...truth.order], (_, k) => ["", k === 6 ? "the last step" : `${k + 1}`]), big);
  return parts;
}

answerPage("Seven shuffled pictures from each of eight runs of a bot. The attempt had to put them in order and say what ended the run.",
  judged.map(({ name, given, wrong, ending, right }) => ({ name: name.replace("run_", "Run "), right, note: !given ? "no answer" : `${wrong === null ? "no order" : `${wrong} wrong`}, ending ${ending ? "right" : "wrong"}` })), showRun);
