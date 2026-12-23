// On the site's front page: fetches Python while the visitor still chooses, so that a game can start at once.
import { about, keep } from "./keep.js";

async function fetchAhead() {
  const { sizes } = await about;
  const quietly = (address, options) => fetch(address, { ...options, priority: "low" });
  // The largest comes last: a browser throws away what is only half there when the visitor moves on.
  for (const name of ["pyodide.mjs", "pyodide-lock.json", "pyodide.asm.mjs", "python_stdlib.zip", "pyodide.asm.wasm"]) {
    const address = new URL(`pyodide/${name}`, import.meta.url).href;
    const response = await (name in sizes ? keep(address, quietly) : quietly(address));
    await response.arrayBuffer();
  }
}

if (!navigator.connection?.saveData) {
  const start = () => fetchAhead().catch(() => {}); // The game's page tries again, and tells.
  if (matchMedia("(hover: hover)").matches) {
    if (document.readyState === "complete") start();
    else addEventListener("load", start);
  } else {
    // A phone may pay for its data, so it waits for a finger on a Play button.
    const touched = async (event) => {
      const link = event.target.closest?.('a[href^="play/"][href$=".html"]');
      if (!link) return;
      const { without } = await about;
      if (without.includes(link.getAttribute("href").split("/")[1])) return; // This game needs no Python.
      removeEventListener("pointerdown", touched);
      start();
    };
    addEventListener("pointerdown", touched);
  }
}
