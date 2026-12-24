# Playtest a three.js game, or any game in a web page

An agent plays your game in a real browser and tells you what was fun and what was confusing. Your game needs no change for the first
report: three.js, React Three Fiber, Phaser, PixiJS or a plain canvas.

## 1. Start

You need Chrome, Edge or Chromium. In the folder of your game:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
```

Success: the first line of `doctor` is `ready`. `init` finds a Vite project or an `index.html` and writes `playtester.toml`. If your page
needs a server, that file says how to start it and where it is:

```toml
[game]
command = "npm run dev"
url = "http://localhost:5173"
```

## 2. Get a report

```bash
playtester run --agent random    # random keys and clicks: finds crashes, costs nothing
playtester run                   # a model plays and says what it thinks. It asks before it starts
```

The agent sees pictures, reads the text and the buttons of your page, and has a keyboard, a mouse and a gamepad. Pointer lock works:
the agent turns the view with `look`. Your game **stands still while the agent thinks**: `requestAnimationFrame`, `THREE.Clock`, timers and
CSS animations all wait, so a slow player does not lose for being slow.

For three.js the report also keeps, after each action, how many objects, draw calls, triangles, geometries and textures there were, and
where everything with a `name` stood. A number that only grows is a leak. The agent never sees these.

## 3. Better reports, with a few lines

A picture does not say what the goal is or when the game has ended. Your game can:

```js
window.playtester?.connect({
  about: "Gather six comets in 45 seconds. Do not fall off the island.",
  state: () => ({ gathered, left }),
});

// and where the game ends:
window.playtester?.won("You gathered every comet.");
```

`window.playtester` exists only while somebody playtests. The `?.` makes these lines do nothing for your players.

| Call | What it does |
|---|---|
| `connect({ about })` | What a new player reads first: the goal and the controls |
| `connect({ observe })` | A function that returns the text for the agent, in place of the text on the page |
| `connect({ state })` | A function that returns an object for you and the report. The agent never sees it |
| `won(text)`, `lost(text)`, `over(text)` | The end |
| `playing()` | A new round has begun in the same page |
| `event(text)` | Something that just happened |
| `action(name, description, run, arguments)` | Offers an action of your own. `run` gets an object with the arguments, may be `async`, and may return a sentence that says what happened |
| `refuse(why)` | Return it from an action that cannot be done now |
| `connect({ controls: ["press"] })` | Keeps some general controls beside your own actions, or all with `true`. Otherwise yours replace them |

Each argument of an action is a list of choices, a type such as `"number"`, or a JSON Schema:

```js
window.playtester?.action("buy", "Buy something in the shop", ({ item }) => shop.buy(item), { item: ["hat", "boat"] });
```

## 4. Several players

For a game with a server, name the server and the players. Each player gets a browser of their own:

```toml
[game]
server = "node server.js"
url = "http://127.0.0.1:8321/"
players = ["red", "blue"]
```

Then `playtester schedule plan.toml` plays it with two agents:

```toml
[[playtest]]
game = "."
mode = "co-op"    # or "multi", if they play against each other
agents = ["random", "random"]
```

The browsers stand still while the agents think, but **your server does not**. A server that only answers what the players do is fine. One
that moves the world by its own clock goes on meanwhile.

`playtester/examples/threejs` has a small game of each kind.

## 5. Good to know

- **Each playtest is a new player**: no cookies and no saved games.
- **Without a graphics card** WebGL is drawn by the processor. The game does not notice, but each action takes longer. A smaller
  `size = "960x540"` under `[screen]` helps.
- **What does not wait:** Web Workers and your server. Sound is silenced.
- **What cannot be read:** words that are drawn into the canvas are seen only in the picture.
- **To remove it**, delete `playtester.toml` and the lines with `window.playtester`.

## 6. For your coding agent

Paste this:

> Set up `playtester` for this web game. Run `uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"`, `playtester init --yes` and `playtester doctor`, and fix what
> `doctor` names until its first line is `ready`. Then add `window.playtester?.connect({ about, state })` and the calls
> `window.playtester?.won(...)` and `window.playtester?.lost(...)` where the game ends. Tell only what a player can know in `about`. Run
> `playtester run --agent random` and show me the report. Ask me before you run `playtester run`: that uses my plan or credits.
