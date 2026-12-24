# A game in a web page

`playtester init` finds an `index.html` and names it in `playtester.toml`. Your game needs no change: the agent sees pictures and
has a keyboard and a mouse, like a person. It needs Chrome, Edge or Chromium on your machine.

If the page needs a server, say how to start it and where it is:

```toml
[game]
command = "npm run dev"
url = "http://localhost:5173"
```
