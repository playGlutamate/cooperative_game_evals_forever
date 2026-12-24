# A game in a web page

`playtester init` finds an `index.html` and names it in `playtester.toml`. Your game needs no change: the agent sees pictures and
has a keyboard and a mouse, like a person. It needs Chrome, Edge or Chromium on your machine.

If the page needs a server, say how to start it and where it is:

```toml
[game]
command = "npm run dev"
url = "http://localhost:5173"
```

## Better reports, with a few lines

Say what the game is about, when it is won, and what a player can do. Put this into your game, after it has loaded:

```js
window.playtester?.connect({
  about: "Roll over the three orbs.",
  observe: () => ({ text: `Orbs left: ${left}`, status: left ? "playing" : "won" }),
  actions: [
    { name: "jump", description: "Jump up", press: ["space"], seconds: 0.3 },
    { name: "buy", description: "Buy an item", do: ({ item }) => shop.buy(item),
      arguments: { type: "object", properties: { item: { type: "string" } }, required: ["item"] } },
  ],
});
```

There is nothing to load or install for it: `window.playtester` is there only while `playtester` plays, and the `?.` makes the line do
nothing for your players.

| Field | Is |
|---|---|
| `name`, `about` | Texts. What a new player reads first |
| `observe` | A function that returns a text, or `{ text, status, events }`. `status` is `playing`, `won`, `lost` or `over` |
| `state` | A function that returns what only you may see, for the report |
| `actions` | Your own actions. `press` is a name for keys; `do` calls your code. To refuse, `throw new playtester.Refused("You cannot pay for that.")` |
| `controls: false` | Only your own actions, without raw keys and mouse |

Call `connect` again whenever something changes, such as other `actions` for a menu.
