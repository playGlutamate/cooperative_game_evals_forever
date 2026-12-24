# The playtester protocol, version 1 (draft)

How a game made in any engine talks to `playtester`, so that any agent can play it. A game needs a TCP socket and JSON, or a
WebSocket if it runs in a browser.

## Connecting

The **game connects to the tester**, never the other way round. The address is in the environment variable
`PLAYTESTER_ADDRESS`, as `host:port`, or `ws://host:port/path` for a browser game. Without that variable an adapter does
nothing at all: it opens no socket and changes no behaviour, so it is harmless in a build that ships.

Every message is one JSON object in UTF-8. Over TCP, each ends with a newline and holds none inside. Over a WebSocket, each is one
text message. Standard output stays free for the engine's own log.

## Messages

The game speaks first:

```json
{"op": "hello", "protocol": "playtester/1", "game": "Moon Garden", "version": "0.3", "engine": "godot 4.5",
 "about": "Plant seeds before the sun rises.",
 "actions": [
   {"name": "move", "description": "Walk one step", "arguments": {"type": "object",
     "properties": {"direction": {"type": "string", "enum": ["up", "down", "left", "right"]}}, "required": ["direction"]}},
   {"name": "wait", "description": "Let time pass", "arguments": {"type": "object",
     "properties": {"seconds": {"type": "number"}}}}],
 "can": ["reset", "seed", "screenshot", "state"]}
```

After that the tester asks and the game answers, one request at a time. Each answer repeats the request's `id`.

| Request | Meaning |
|---|---|
| `{"id": 1, "op": "reset", "seed": 7}` | Start again. `seed` is left out if the game cannot use one |
| `{"id": 2, "op": "act", "name": "move", "arguments": {"direction": "up"}}` | Do one action, and answer when its effect can be seen |
| `{"id": 3, "op": "observe", "screenshot": true}` | Say what a player sees now, and change nothing |
| `{"id": 4, "op": "quit"}` | Answer, then close |

Every answer to `reset`, `act` and `observe` is an observation. Only `id`, `ok` and `status` are required:

```json
{"id": 2, "ok": true, "status": "playing", "text": "You are at the well. The sky is getting lighter.",
 "state": {"seeds": 3}, "screenshot": "<base64 PNG>", "events": ["picked up a seed"]}
```

- `status` is `playing`, `won`, `lost` or `over`.
- `text` and `screenshot` are what a player may know. `state` is for the game's maker and the report. **Agents never see it** unless
  the maker asks for that.
- A request that cannot be done answers `{"id": 2, "ok": false, "error": "There is a wall."}`. It must not end the game.

## Time

A game that runs by itself stands still between requests. `act` lets time pass until the action's effect can be seen, and says in
the action's description how long that is. So a slow agent and a fast one play the same game.

## What an adapter must get right

1. Unknown fields are ignored, on both sides. That is how the protocol grows without a new version.
2. An unknown `op` answers `ok: false`.
3. All engine calls happen on the engine's main thread.
4. When the connection closes, the game quits, so nothing is left running.
