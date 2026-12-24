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

Launchers and editors sometimes drop environment variables, so an adapter may take the same two values from its command line as well.
A game that a person started by hand in an editor finds them in a file: while `playtester play --listen` waits, or any command with `by_hand = true` under `[game]`, there is a
`.playtester/connect.json` in the game's repository, `{"address": "127.0.0.1:41873", "token": "..."}`. For a WebSocket, the two make
`ws://<address>/<token>`. An adapter reads that file only
when the person asks for it, in a menu for example, and never in a build that ships.

Every message is one JSON object in UTF-8 without a byte order mark. Over TCP, each ends with a newline and holds none inside; a
reader accepts `\r\n` too. Over a WebSocket, each is one text message. Both sides must accept messages of up to 64 MiB: a picture is
easily 3 MB in one line, and some libraries stop at 64 KB unless told otherwise. A whole number may arrive as `7` or `7.0`. Standard
output stays free for the engine's own log.

## 2. The game says hello

The game speaks first, once, as soon as it could answer a request. That is after the first frame is drawn, and may take minutes the
first time: the tester waits 120 seconds unless `playtester.toml` says otherwise.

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
- `can` lists what this running game is able to do: `reset`, `seed`, `screenshot`, `frames`, `state`, `together` and `replay`. It is decided at the start, not
  when the game is built: without a display, for example, there is no `screenshot`. What is not in the list is never asked for.
- `replay` is a promise: the same seed and the same actions, in a fresh game, give the same text, events, status, state and time.
  Whoever turns on the rule `replay` for a playtest has that checked. Leave it out if chance or a clock decides anything.
- A game without `reset` is no mistake. The tester then ends the program and starts it again. If such a game has `seed` in `can`, it
  takes the seed from the environment variable `PLAYTESTER_SEED` when it starts.

If the tester cannot accept the hello, it sends `{"op": "refused", "error": "<why>"}` and closes. An adapter does well to log it.

## 3. The tester asks, the game answers

One request at a time. The tester never sends the next one before it has the answer, and each answer repeats the request's `id`.

| Request | Meaning |
|---|---|
| `{"id": 1, "op": "reset", "seed": 7}` | Start again from the beginning. `seed` is a whole number from 0 to 2147483647. It is there only if `can` has `seed`, and even then not always |
| `{"id": 2, "op": "act", "name": "move", "arguments": {"direction": "up"}}` | Do one action, and answer when its effect can be seen |
| `{"id": 3, "op": "observe"}` | Say what a player sees now, and change nothing |
| `{"id": 4, "op": "quit"}` | Answer `{"id": 4, "ok": true}`, then exit |

`reset`, `act` and `observe` may hold `"screenshot": true`. Then, and only then, the answer holds a picture. If it cannot be taken this
time, answer without it; that is no error.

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
| `screenshot` | A PNG or JPEG in base64, **at most 1280 pixels on its longest side**. The adapter makes a larger one smaller | Yes |
| `time` | Seconds of game time since the last reset. In a run's `transcript.jsonl` it is `game_time` | Yes |
| `state` | Any JSON object, for the game's maker and the report | **No**, unless the maker asks for that |
| `problems` | Errors of the engine or the game's code since the last answer, as strings, with file and line if known | **No**. They go into the report |

**When something cannot be done**, answer `{"id": 2, "ok": false, "error": "There is a wall."}`. The agent reads the sentence, so write
it for a player. It means that nothing was done and no game time passed. This is also the answer to an unknown `op`, an unknown action, wrong arguments,
and an `act` after the game has ended.

## 4. Time

A game that runs by itself **stands still between requests**, so a slow agent and a fast one play the same game. `reset` and `act` let
time pass until the effect can be seen, then stop it again. The action's description says how long that is. Wherever an argument
is called `seconds`, it means game time.

A game that cannot stand still, such as one on a live server, says `"real_time": true` in `hello`.

The answer may come many frames later, after a level has loaded for example. It has a time limit, 60 seconds unless `playtester.toml`
says otherwise; after that the tester reports that the game hangs, and ends it. A game that needs longer may send
`{"id": 2, "busy": true}` now and then, and later the real answer. Each one starts the limit again.

## 5. If you need it

**Several players.** `hello` holds `"players": ["red", "blue"]`. Then `act` and `observe` always hold `"player": "red"`, and the answer
is what that player sees; `reset` answers for the first one. An observation may hold `"turn": ["blue"]`, the players who may act now.
Without it, all of them may; the act of anybody else is refused. Each player has a `status` of their own: `won` for one can be
`lost` for another.

**Players who act at the same time.** If `can` has `together`, the tester may send one `act` for several players:

```json
{"id": 5, "op": "act", "together": {"red": {"name": "move", "arguments": {"direction": "up"}}, "blue": {"name": "jump"}}}
```

The game begins all of them at the same moment and lets time pass once, until the longest is done. The answer holds an observation,
or a refusal, for each of these players: `{"id": 5, "ok": true, "players": {"red": {"ok": true, "status": "playing"}, "blue": {...}}}`.
Who is left out does nothing meanwhile. Without `together`, the tester sends one `act` after the other.

**Actions that change**, in a menu, a shop or a fight. An observation may hold `actions`: the complete list of what works now. Each
entry is the name of an action that the game has described before, or a whole description like those in `hello`. The list counts until
an observation holds another one. A `reset` brings back the list from `hello`.

**Several pictures of one action.** The last picture hides what happened on the way. If `can` has `frames`, an `act` may hold
`"frames": 4`. Then the answer holds `"frames": ["<base64>", ...]`, that many pictures or fewer, evenly spread over the action, oldest
first, the last picture not among them.

**Controls that fit every game.** Many games describe no actions of their own on the first day. An adapter offers these instead, or as
well, with exactly these names and arguments, so that an agent finds the same ones in every engine. Offer only those that work.

| Action | Arguments. Those with `?` may be left out |
|---|---|
| `press` | `keys`: a list of keys held together, then released. `seconds?`: how long, 0.1 |
| `click` | `x`, `y`, `button?`: `left`, `right` or `middle`, `double?`: false, `seconds?`: how long it is held, 0.1 |
| `move_mouse` | `x`, `y` |
| `drag` | `x`, `y`, `to_x`, `to_y`, `button?`, `seconds?`: 0.3 |
| `scroll` | `x`, `y`, `down?` and `right?`: notches, negative for up and left |
| `type_text` | `text` |
| `gamepad` | `buttons?`: a list, `left?` and `right?`: `[x, y]` of a stick from -1 to 1, where up is +1, `seconds?`: 0.1 |
| `input` | `actions`: a list of names from the engine's own input map, held together, `seconds?`: 0.1 |
| `wait` | `seconds` |

- `x` and `y` are pixels of the picture as it was sent, from its top left corner. If the adapter made the picture smaller, it makes the
  place larger again.
- Nothing stays held between two actions.
- Keys: `a` to `z`, `0` to `9`, `f1` to `f12`, `up`, `down`, `left`, `right`, `space`, `enter`, `escape`, `tab`, `backspace`, `delete`, `insert`,
  `home`, `end`, `page_up`, `page_down`, `shift`, `ctrl`, `alt`, `right_shift`, `right_ctrl`, `right_alt`, and any other printed character as
  itself, such as `-`. The tester turns other common spellings, such as `ArrowUp` and `Space`, into these, so an adapter needs only these.
- Gamepad buttons: `a`, `b`, `x`, `y`, `lb`, `rb`, `lt`, `rt`, `back`, `start`, `left_stick`, `right_stick`, `dpad_up`, `dpad_down`, `dpad_left`,
  `dpad_right`.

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
