// Loaded first on a game's page. Sends what the page asks of its server to the same server, run by Python in worker.js.
// Until Python is there, `browserGame.first` answers what the page asks at the start, so the game shows at once.
{
  const { game, first } = window.browserGame;
  const keeper = new URL("../runtime/keep.js", document.currentScript.src).href;
  const waiting = new Map();
  let count = 0;
  let ready = false;
  let acted = false;
  let progress = 0;
  let broken = "";
  let telling = false;
  setTimeout(() => { telling = true; tell(); }, 600); // Nothing to say if Python is here already.

  /** In the bar above the game, in place of its invitation, so that it covers nothing. */
  function tell() {
    const [note, invitation] = ["loading", "invitation"].map((id) => parent.document.getElementById(id));
    if (!note || !(telling || broken)) return;
    const done = ready && !broken;
    note.hidden = done;
    invitation.hidden = !done;
    note.textContent = broken || (progress < 90 ? `Loading 6 MB, only once: ${progress}%` : "Starting the game…");
    if (!broken) return;
    const again = Object.assign(parent.document.createElement("button"), { type: "button", textContent: "Try again" });
    again.onclick = async () => {
      // Whatever is stored may be the reason.
      await import(keeper).then((keep) => keep.forget()).catch(() => {});
      location.reload();
    };
    note.append(again);
  }

  function fail(why) {
    if (broken) return; // The first reason is the cause, and later ones follow from it.
    broken = `The game could not start (${why}).`;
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
    if ("progress" in data) progress = data.progress;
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
