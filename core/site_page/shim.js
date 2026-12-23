// Loaded first on a game's page. Sends what the page asks of its server to the same server, run by Python in worker.js.
// Until Python is there, `browserGame.first` answers what the page asks at the start, so the game shows at once.
{
  const { game, first } = window.browserGame;
  const waiting = new Map();
  let count = 0;
  let ready = false;
  let acted = false;
  let progress = 0;
  let broken = "";
  let note;
  setTimeout(tell, 600); // Nothing to say if Python is here already.

  function tell() {
    if (!document.body) return;
    if (ready && !broken) {
      note?.remove();
      note = undefined;
      return;
    }
    if (!note) {
      note = document.createElement("div");
      note.setAttribute("role", "status");
      note.style.cssText =
        "position:fixed;z-index:9999;left:50%;bottom:1.25rem;transform:translateX(-50%);width:max-content;max-width:92vw;box-sizing:border-box;" +
        "padding:.7rem 1.1rem;border-radius:.6rem;background:#111827;color:#fff;border:1px solid #ffffff55;" +
        "font:600 1rem/1.4 system-ui,sans-serif;text-align:center;box-shadow:0 .5rem 2rem #0008";
      document.body.append(note);
    }
    if (!broken) {
      note.textContent = progress < 90 ? `Loading the first game, 6 MB, only once: ${progress}%` : "Starting the game…";
      return;
    }
    const again = Object.assign(document.createElement("button"), { type: "button", textContent: "Try again" });
    again.style.cssText = "margin-left:.75rem;padding:.5rem .9rem;border:0;border-radius:.4rem;font:inherit;cursor:pointer";
    again.onclick = () => location.reload();
    note.replaceChildren(broken, again);
  }

  function fail(why) {
    broken = `The game could not start (${why}).`;
    if (!document.body) addEventListener("DOMContentLoaded", tell);
    for (const { refuse } of waiting.values()) refuse(new Error(why));
    waiting.clear();
    tell();
  }

  let worker;
  try {
    worker = new Worker(new URL("../runtime/worker.js", document.currentScript.src), { type: "module" });
  } catch {
    // Browsers start no worker for a page that was opened from disk.
    worker = { postMessage() {} };
    fail("open it through a web server, not from disk");
  }
  worker.onerror = (event) => fail(event.message || "the download failed");
  worker.onmessage = ({ data }) => {
    if ("progress" in data) {
      progress = data.progress;
      if (!note) return;
    }
    if (data.ready) ready = true;
    else if (data.broken) return fail(data.broken);
    else if ("id" in data) {
      const { answer } = waiting.get(data.id);
      waiting.delete(data.id);
      answer(new Response(data.body, { status: data.status, headers: { "Content-Type": data.type } }));
    }
    tell();
  };
  worker.postMessage({ game });

  const network = window.fetch.bind(window);
  window.fetch = (resource, options = {}) => {
    const path = /\/?(api\/.*)$/.exec(String(resource.url ?? resource))?.[1];
    if (!path) return network(resource, options);
    const method = (options.method ?? "GET").toUpperCase();
    if (method === "GET" && !acted && path in first) {
      return Promise.resolve(new Response(first[path], { headers: { "Content-Type": "application/json" } }));
    }
    acted ||= method !== "GET";
    if (broken) return Promise.reject(new Error("it did not start"));
    return new Promise((answer, refuse) => {
      waiting.set(++count, { answer, refuse });
      worker.postMessage({ id: count, method, path: `/${path}`, body: options.body ?? "" });
    });
  };

  // A page may name its pictures from the root of its server. Here the game lives in a folder.
  const source = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src");
  Object.defineProperty(HTMLImageElement.prototype, "src", {
    ...source,
    set(value) {
      source.set.call(this, /^\/[^/]/.test(value) ? `.${value}` : value);
    },
  });
}
