// Python, and one game's server in it. The page sends {id, method, path, body}, one request after the other.
import { about, keep } from "./keep.js";
import { loadPyodide } from "./pyodide/pyodide.mjs";

const here = (name) => new URL(name, import.meta.url).href;
let ask;

function fail(name, why) {
  postMessage({ broken: `${name}: ${why}` });
  throw new Error(`${name}: ${why}`);
}

/** Counts what arrives, up to 90: starting Python is the rest. */
function countDownloads(sizes) {
  const network = self.fetch.bind(self);
  const total = Object.values(sizes).reduce((a, b) => a + b);
  let done = 0;
  let told = 0;
  self.fetch = async (resource, options) => {
    const name = String(resource.url ?? resource).split("/").pop();
    const large = name in sizes;
    const answer = large ? keep(String(resource.url ?? resource), network) : network(resource, options);
    const response = await answer.catch((error) => fail(name, error.message));
    if (!response.ok && large) fail(name, response.status); // Pyodide itself would wait forever.
    if (!response.ok || !response.body || !large) return response;
    const counted = response.body.pipeThrough(new TransformStream({
      transform(chunk, controller) {
        done += chunk.byteLength;
        controller.enqueue(chunk);
        const progress = Math.min(90, Math.floor((90 * done) / total));
        if (progress > told) postMessage({ progress: (told = progress) });
      },
    }));
    return new Response(counted, { status: response.status, headers: response.headers });
  };
}

async function start(game) {
  countDownloads((await about).sizes);
  const [python, files] = await Promise.all([
    loadPyodide({ indexURL: here("pyodide/") }),
    fetch(here(`../${game}/game.zip`)).then((response) => {
      if (!response.ok) throw new Error(`game.zip: ${response.status}`);
      return response.arrayBuffer();
    }),
  ]);
  python.unpackArchive(files, "zip", { extractDir: "/repository" });
  python.runPython("import sys; sys.path.insert(0, '/repository')");
  ask = python.runPython("from start_game import answer; answer");
  postMessage({ ready: true });
}

let turn = Promise.resolve();
self.onmessage = ({ data }) => {
  if (data.game) {
    turn = start(data.game).catch((error) => postMessage({ broken: error.message.trim().split("\n").pop() }));
    return;
  }
  turn = turn.then(() => {
    if (!ask) return;
    let status, type, body;
    try {
      const answer = ask(data.method, data.path, data.body);
      [status, type, body] = answer.toJs();
      answer.destroy();
    } catch (error) {
      [status, type, body] = [500, "application/json", JSON.stringify({ error: error.message })];
    }
    postMessage({ id: data.id, status, type, body });
  });
};
