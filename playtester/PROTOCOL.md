# The playtester protocol, version 1

How a game made in any engine talks to `playtester`, so that any agent can play it. A game needs a TCP socket and JSON, or a
WebSocket if it runs in a browser. The first four sections are all that a small adapter needs.
`playtester conformance` starts a game and says in plain words what its adapter gets wrong.

## 1. Connecting

The **game connects to the tester**, never the other way round. The tester starts the game with two environment variables:

| Variable | Holds |
|---|---|
| `PLAYTESTER_ADDRESS` | `host:port`, such as `127.0.0.1:41873` |
| `PLAYTESTER_TOKEN` | A secret for this one run. The game repeats it in `hello`, so that no other program on the machine can pose as the game |

Without `PLAYTESTER_ADDRESS` an adapter does nothing at all: it opens no socket and changes no behaviour, so it is harmless in a
build that ships.

A page in a browser has no environment variables. It gets one query parameter instead, which holds the token too:
`?playtester=ws://127.0.0.1:41873/<token>`.

Every message is one JSON object in UTF-8. Over TCP, each ends with a newline (`\n`) and holds none inside. Over a WebSocket, each
is one text message. No message may be larger than 64 MiB. Standard output stays free for the engine's own log.

## 2. The game says hello

The game speaks first, once, as soon as it could answer a request:

```json
{"op": "hello", "protocol": "playtester/1", "token": "<PLAYTESTER_TOKEN>",
 "game": "Moon Garden", "version": "0.3", "engine": "godot 4.5",
 "about": "Plant seeds before the sun rises.",
 "actions": [
   {"name": "move", "description": "Walk one step", "arguments": {"type": "object",
     "properties": {"direction": {"type": "string", "enum": ["up", "down", "left", "right"]}}, "required": ["direction"]}},
   {"name": "wait", "description": "Let time pass", "arguments": {"type": "object",
     "properties": {"seconds": {"type": "number", "minimum": 0.1, "maximum": 10}}, "required": ["seconds"]}}],
 "can": ["reset", "seed", "screenshot", "state"]}
```

- Required: `op`, `protocol`, `token`, `game` and `actions`. Over a WebSocket the address already holds the token, so it may be left
  out there.
- `about` is what a player reads before the first move: the goal and the controls. An agent sees it.
- An action's `name` has 1 to 64 letters, digits, `_` or `-`. Its `arguments` are a JSON Schema of type `object`; an action without
  arguments leaves them out.
- `can` lists what the game is able to do. What is not in the list is never asked for. A game without `reset` is started again
  instead.

If the tester cannot accept the hello, it sends `{"op": "refused", "error": "<why>"}` and closes. An adapter does well to log it.

## 3. The tester asks, the game answers

One request at a time. The tester never sends the next one before it has the answer, and each answer repeats the request's `id`.

| Request | Meaning |
|---|---|
| `{"id": 1, "op": "reset", "seed": 7}` | Start again from the beginning. `seed` is there only if the game can use one, and even then not always |
| `{"id": 2, "op": "act", "name": "move", "arguments": {"direction": "up"}}` | Do one action, and answer when its effect can be seen |
| `{"id": 3, "op": "observe"}` | Say what a player sees now, and change nothing |
| `{"id": 4, "op": "quit"}` | Answer `{"id": 4, "ok": true}`, then exit |

`reset`, `act` and `observe` may hold `"screenshot": true`. Then, and only then, the answer holds a picture.

The answer to `reset`, `act` and `observe` is an observation. Only `id`, `ok` and `status` are required:

```json
{"id": 2, "ok": true, "status": "playing", "text": "You are at the well. The sky is getting lighter.",
 "events": ["picked up a seed"], "screenshot": "<base64>", "state": {"seeds": 3}, "problems": []}
```

| Field | Holds | Does the agent see it? |
|---|---|---|
| `status` | `playing`, `won`, `lost`, or `over` for an end that is neither | Yes |
| `text` | What a player can know now, in words | Yes |
| `events` | What happened since the last answer, one short sentence each | Yes |
| `screenshot` | A PNG or JPEG in base64, in the size the game is drawn. The tester makes it smaller if it must | Yes |
| `state` | Any JSON object, for the game's maker and the report | **No**, unless the maker asks for that |
| `problems` | Errors and warnings from the engine or the game's code since the last answer, as strings | **No**. They go into the report |

**When something cannot be done**, answer `{"id": 2, "ok": false, "error": "There is a wall."}`. The agent reads the sentence, so write
it for a player. It must not end or change the game. This is also the answer to an unknown `op`, an unknown action, wrong arguments,
and an `act` after the game has ended.

## 4. Time

A game that runs by itself **stands still between requests**, so a slow agent and a fast one play the same game. `reset` and `act` let
time pass until the effect can be seen, then stop it again. The action's description says how long that is.

A game that cannot stand still, such as one on a live server, says `"real_time": true` in `hello`.

A request has a time limit, 30 seconds unless `playtester.toml` says otherwise. A game that needs longer sends
`{"id": 2, "busy": true}` now and then, at least every 10 seconds, and later the real answer. Each one starts the limit again.

## 5. If you need it

**Several players.** `hello` holds `"players": ["red", "blue"]`. Then `act` and `observe` always hold `"player": "red"`, and the answer
is what that player sees; `reset` answers for the first one. An observation may hold `"turn": ["blue"]`, the players who may act now.
Without it, all of them may.

**Actions that are not always possible.** An observation may hold `"actions": ["move", "wait"]`, the names that make sense now. Without
it, all of them do.

**Pointing at the picture.** An argument that is a place on the screen has `"format": "screen-x"` or `"format": "screen-y"` in its
schema, and counts pixels of the screenshot from its top left corner. If the tester has shown the agent a smaller picture, it converts
the numbers, so the game always gets pixels of the picture that it sent.

**Generic controls.** An adapter can offer these without knowing the game. Use these names and arguments, so that all engines agree:

| Action | Arguments |
|---|---|
| `press` | `keys`: a list of key names held together; `seconds`: how long, 0.1 if left out |
| `click` | `x`, `y` with the formats above; `button`: `left`, `right` or `middle`, `left` if left out |
| `wait` | `seconds` |

Key names are those of the web's [`KeyboardEvent.key`](https://developer.mozilla.org/docs/Web/API/UI_Events/Keyboard_event_key_values),
such as `a`, `ArrowUp`, `Enter`, `Escape` and `Shift`, and `Space` for the space bar.

## 6. What an adapter must get right

1. Fields that it does not know are ignored, on both sides. That is how the protocol grows without a new version.
2. An unknown `op` answers `ok: false`, and the game goes on.
3. All engine calls happen on the engine's main thread.
4. When the connection closes, or cannot be made within 10 seconds, the game quits. So nothing is left running.
5. An error in the game's own code while it handles a request is caught and goes into `problems`. If the game cannot go on, let it
   crash: the tester sees the closed connection, and reports the exit code and the end of the log.

## 7. Versions

`playtester/1` stays readable for good. New optional fields can appear in it at any time. Only a change that would break an existing
game gets a new number, and a tester that knows version 2 will still accept version 1.
