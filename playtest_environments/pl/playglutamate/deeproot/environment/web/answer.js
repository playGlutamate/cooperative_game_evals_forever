"use strict";
// What all pages about an answer share: the head, the row of items and the keys. Text only reaches the page as textContent.

const told = JSON.parse(document.getElementById("told").textContent);
const el = (tag, props = {}, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children.filter((child) => child || child === 0)); return node; };
const place = (id) => document.getElementById(id);

function heading(lead) {
  place("task").textContent = told.task.replaceAll("_", " ");
  place("result").className = told.passed ? "yes" : "no";
  place("result").textContent = `${told.passed ? "Passed" : "Not passed"}. ${told.who}: ${told.summary}`;
  place("lead").textContent = lead;
}

// `items` is a list of { name, right, note }. `show(n)` returns what the stage shows for one of them.
function answerPage(lead, items, show) {
  heading(lead);
  const buttons = items.map(({ name, right, note }, n) => {
    const button = el("button", { type: "button" }, el("span", { className: right ? "yes" : "no", textContent: right ? "✓ " : "✗ " }), name, el("small", { textContent: note }));
    button.addEventListener("click", () => choose(n));
    return button;
  });
  let now = -1;
  const choose = (n) => {
    now = (n + items.length) % items.length;
    buttons.forEach((button, k) => button.setAttribute("aria-pressed", String(k === now)));
    buttons[now].scrollIntoView({ block: "nearest", inline: "nearest" });
    place("stage").replaceChildren(...[show(now)].flat());
  };
  place("items").replaceChildren(...buttons);
  addEventListener("keydown", (e) => {
    const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!by || e.target instanceof HTMLInputElement || e.ctrlKey || e.metaKey || e.altKey) return;
    e.preventDefault(); choose(now + by);
  });
  // The first one that went wrong says the most.
  const wrong = items.findIndex(({ right }) => !right);
  choose(Math.max(0, wrong));
  document.documentElement.dataset.ready = "yes";
}
