// On the site's front page: fetches Python while the visitor still chooses, so that a game can start at once.
// The largest comes last: a browser throws away what is only half there when the visitor moves on.
const files = ["pyodide.mjs", "pyodide-lock.json", "pyodide.asm.mjs", "python_stdlib.zip", "pyodide.asm.wasm"];

async function fetchAhead() {
  for (const name of files) {
    const response = await fetch(new URL(`pyodide/${name}`, import.meta.url), { priority: "low" });
    await response.arrayBuffer(); // The browser keeps it for the game's page.
  }
}

if (!navigator.connection?.saveData) {
  const start = () => fetchAhead().catch(() => {}); // The game's page tries again, and tells.
  if (document.readyState === "complete") start();
  else addEventListener("load", start);
}
