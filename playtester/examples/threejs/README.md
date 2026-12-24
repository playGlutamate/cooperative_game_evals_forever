# Two small three.js games to try `playtester` with

- `comet_garden`: one player, 3D, in real time. Eight lines at the end of `main.js` tell an agent the goal, the score and the end.
- `two_keepers`: two players who need each other, one browser each, over a server with WebSockets.

Copy one to a folder of your own. In that folder:

```bash
npm install
playtester init
playtester run --agent random
```

`two_keepers` brings its own `playtester.toml`, because a game for two must say who the players are. Play it with two agents:

```bash
playtester schedule plan.toml
```
