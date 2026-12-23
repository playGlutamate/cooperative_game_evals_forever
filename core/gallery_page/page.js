"use strict";
// Starts games and copies commands. Watching needs no script: those are plain links.

async function play(button) {
  const state = button.closest(".front").querySelector(".state");
  // Opened at once, because browsers block windows that appear long after the click.
  const tab = window.open("", "_blank");
  button.disabled = true; state.classList.remove("bad"); state.textContent = "Starting…";
  try {
    const reply = await fetch("/play", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ game: button.dataset.game }) });
    if (!reply.ok) throw new Error(await reply.text());
    const { url } = await reply.json(), link = Object.assign(document.createElement("a"), { href: url, target: "_blank", rel: "noopener", textContent: url });
    if (tab) { tab.opener = null; tab.location = url; }
    state.replaceChildren(tab ? "It runs at " : "Open it here: ", link);
  } catch (error) {
    tab?.close();
    state.classList.add("bad");
    state.textContent = error instanceof TypeError ? "The gallery has stopped. Start it again in the terminal." : error.message;
  }
  button.disabled = false;
}

async function copy(button) {
  const code = button.parentElement.querySelector("code"), before = button.innerHTML;
  try { await navigator.clipboard.writeText(button.dataset.copy); button.textContent = "Copied"; } catch {
    getSelection().selectAllChildren(code); button.textContent = "Selected";
  }
  setTimeout(() => { button.innerHTML = before; }, 1600);
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (button?.dataset.game) play(button);
  if (button?.dataset.copy) copy(button);
});
