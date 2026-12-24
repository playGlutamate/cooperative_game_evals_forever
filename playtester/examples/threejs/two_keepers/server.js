// The one who knows the truth. It acts only when a player has moved, so it can wait as long as the players do.
import { createReadStream, existsSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, posix } from "node:path";
import { fileURLToPath } from "node:url";
import { WebSocketServer } from "ws";

const here = dirname(fileURLToPath(import.meta.url));
const KINDS = { ".html": "text/html", ".js": "text/javascript" };
const http = createServer((request, response) => {
  const path = posix.normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
  const file = path.startsWith("/three/") ? join(here, "node_modules/three/build", path.slice(7)) : join(here, path === "/" ? "index.html" : path);
  if (!file.startsWith(here) || !KINDS[extname(file)] || !existsSync(file)) return response.writeHead(404).end();
  response.writeHead(200, { "Content-Type": KINDS[extname(file)] });
  createReadStream(file).pipe(response);
});

// `#` wall, `a` the plate outside, `A` its gate, `b` the plate inside, `B` its gate, `*` the lamp, 1 and 2 the keepers
const MAP = ["###########", "#1  #     #", "#   #  b  #", "# a A     #", "#   #######", "#2  B    *#", "###########"];
const find = (sign) => MAP.flatMap((row, y) => [...row].flatMap((one, x) => (one === sign ? [[x, y]] : [])))[0];
const STEPS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
const keepers = [{ name: "red", at: find("1") }, { name: "blue", at: find("2") }];
const sockets = [null, null];
let lit = false;

const on = (sign) => keepers.some((one) => String(one.at) === String(find(sign)));
const open = () => ({ A: on("a"), B: on("b") });
const tell = () => {
  const words = { map: MAP, keepers, open: open(), lit };
  sockets.forEach((socket, you) => socket?.send(JSON.stringify({ ...words, you })));
};
new WebSocketServer({ server: http }).on("connection", (socket) => {
  const you = sockets.indexOf(null);
  if (you < 0) return socket.close();
  sockets[you] = socket;
  socket.on("message", (data) => {
    const step = STEPS[String(data)];
    if (!step || lit) return;
    const next = keepers[you].at.map((one, i) => one + step[i]);
    const sign = MAP[next[1]][next[0]];
    const blocked = sign === "#" || (sign in open() && !open()[sign]) || String(keepers[1 - you].at) === String(next);
    if (!blocked) keepers[you].at = next;
    lit = String(keepers[you].at) === String(find("*"));
    tell();
  });
  socket.on("close", () => (sockets[you] = null));
  tell();
});
http.listen(Number(process.env.PORT ?? 8321), "127.0.0.1", () => console.log("Two Keepers: http://127.0.0.1:8321/"));
