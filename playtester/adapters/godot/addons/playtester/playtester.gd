extends Node
## Lets an agent play this game. The game connects out to `playtester`, then stands still between two actions.
##
## Without the environment variable PLAYTESTER_ADDRESS this node does nothing: it opens no socket, reads no file and
## changes no behaviour. So every call below is safe in a build that ships.
##
## A game needs no code at all to be played with its own Input Map, keys, mouse and pictures. These lines make it better:
## [codeblock]
## func _ready():
##     Playtester.about = "Plant ten seeds before the sun rises."
##     Playtester.action("plant", "Plant a seed where you stand", plant, {"kind": ["rose", "tulip"]})
##     Playtester.describe(func(): return "You have %d seeds." % seeds)
##     Playtester.on_reset(new_game)
## # ... and where the game ends:
##     Playtester.won()
## [/codeblock]

## One frame has passed, and it took so much game time.
signal _ticked(step: float)

const VERSION := "0.1.0"
const PROTOCOL := "playtester/1"
const CONNECT_SECONDS := 10.0
const LARGEST_MESSAGE := 64 * 1024 * 1024
## An action of the game's own that awaits something must end within this much game time.
const LONGEST_ACTION := 30.0
const FOLDER := "res://addons/playtester/"

## What a new player reads first: the goal and the controls. The agent sees it.
var about := ""

## How long the game goes on after an action, in seconds, before the agent sees it. A game that was at rest before the
## action always goes on until it is at rest again.
var settle := 0.1

## Without pictures, for a game with several players whose screen shows what only one of them may know.
var pictures := true

var _active := false
var _fps := 60.0
var _fixed := false
var _fast := false

var _stream: StreamPeerTCP
var _received := PackedByteArray()
var _control_characters := RegEx.create_from_string("[\\x{01}-\\x{08}\\x{0B}-\\x{1F}]")
var _pending: Variant = null
var _asking := ""
var _together := false
var _leaving := false

var _controls: RefCounted
var _screen: RefCounted
var _errors: Object

var _actions := {}
var _wanted_controls: Variant = null
var _describers: Array[Callable] = []
var _states: Array[Callable] = []
var _reset := Callable()
var _turn := Callable()
## Who plays. With one player this stays empty, and the only key of the next three is "".
var _players: Array[String] = []
var _own_inputs := {}
var _events := {"": []}
var _status := {"": "playing"}
var _ending := {"": ""}
var _greeted := false

var _time := 0.0
var _at_rest := false
var _scene: Node
var _told := {}
var _step_started := 0
var _skip_drawing := false
var _slowness := 0
var _late := 0
var _film: Array = []
var _film_every := 0
var _film_count := 0
var _film_frame := 0


#region For the game's maker


## True while an agent is playing. For the rare case in which the game should behave differently.
func is_active() -> bool:
	return _active


## Offers an action. `arguments` maps the name of each one to a list of choices, a type such as TYPE_INT, or a whole
## JSON Schema as a Dictionary (with a "default", it may be left out). `function` gets them in the same order.
##
## The function may return a sentence that says what happened, or [method refuse] with the reason why it cannot be done.
## It may `await`: the agent sees the game when it is finished. Offer an action again to replace it. It goes away with
## the node that it belongs to, so a menu and a level can each offer their own.
##
## With several players, the function gets the name of the one who acts before its other arguments, and `only` may list
## those who have this action.
func action(name: String, description: String, function: Callable, arguments := {}, only := []) -> void:
	if _active:
		_actions[name] = {
			"description": description, "function": function, "arguments": arguments.duplicate(true), "only": only
		}


## Names the players of a game for several. Call it before the first picture, in the first scene or an autoload.
##
## `who` is a list of names, or a Dictionary that also says which actions of the Input Map belong to whom, for a game on
## one keyboard: `{"red": ["red_left", "red_right"], "blue": ["blue_left", "blue_right"]}`.
func players(who: Variant) -> void:
	if not _active:
		return
	if _greeted:
		_errors.add("Playtester.players() came too late. Call it in _ready of the first scene or of an autoload.")
		return
	_players.clear()
	_own_inputs = who if who is Dictionary else {}
	for name: Variant in who:
		_players.append(str(name))
	for all: Dictionary in [_events, _status, _ending]:
		all.clear()
	_begin_anew()


## Only for a game with turns: gives a function that returns who may act now, as a name or a list of names. Without it
## all players act at the same time.
func turn(function: Callable) -> void:
	_turn = function


## In a game with a server and a program for each player: the name of the one who plays here, or nothing.
func player_name() -> String:
	return OS.get_environment("PLAYTESTER_PLAYER") if _active else ""


## Takes an action back.
func remove_action(name: String) -> void:
	_actions.erase(name)


## Which general controls the agent has beside your own actions, such as ["input", "click", "wait"]. Without this call it
## has all that fit the game as long as you offer no action, and none of them as soon as you offer one.
func controls(names: Array) -> void:
	_wanted_controls = names


## Gives a function that returns, as text, what a player can know now. It takes the place of the text that is read from
## the screen. Several nodes may each give one. With several players it gets the name of the one who asks.
func describe(function: Callable) -> void:
	_add(_describers, function)


## Gives a function that returns a Dictionary for you and the report. The agent never sees it.
func state(function: Callable) -> void:
	_add(_states, function)


## Tells the agent about something that just happened, in one short sentence. With several players: all of them, or the
## one that is named.
func event(text: String, player := "") -> void:
	if _active:
		for who in _whom(player):
			_events[who].append(text)


## Gives the function that starts the game again from the beginning. If it takes an argument, it gets a seed. Without
## it the program is ended and started again, which always works and takes a little longer.
func on_reset(function: Callable) -> void:
	_reset = function


## The game is won. With several players: by all of them, or by the one that is named.
func won(text := "", player := "") -> void:
	_finish("won", text, player)


func lost(text := "", player := "") -> void:
	_finish("lost", text, player)


## For an end that is neither.
func over(text := "", player := "") -> void:
	_finish("over", text, player)


## Return this from an action's function: `return Playtester.refuse("There is a wall.")`
func refuse(reason: String) -> Dictionary:
	return {"playtester_refused": reason}


#endregion


func _init() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_active = OS.has_environment("PLAYTESTER_ADDRESS") and not Engine.is_editor_hint()
	if _active:
		_errors = load(FOLDER + "errors.gd").start()


func _ready() -> void:
	if _active:
		_play()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_leaving = true


func _exit_tree() -> void:
	if not _active or _stream == null:
		return
	# The game ended itself, from its own menu for example. That is an end, not a crash.
	if _pending != null:
		var seen := {}
		for who in _whom(""):
			var status: String = _status[who] if _status[who] != "playing" else "over"
			seen[who] = {"ok": true, "status": status, "events": _events[who] + ["The game closed itself."]}
		var answer: Dictionary = {"ok": true, "players": seen} if _together else seen.get(_asking, seen.values()[0])
		answer["id"] = _pending
		_send(answer)
	_stream.disconnect_from_host()


func _add(list: Array[Callable], function: Callable) -> void:
	if _active and function not in list:
		list.append(function)


func _finish(status: String, text: String, player: String) -> void:
	if not _active:
		return
	for who in _whom(player):
		if _status[who] == "playing":
			_status[who] = status
			_ending[who] = text


## The one that is named, or everybody.
func _whom(player: String) -> Array:
	if player == "" or _players.is_empty():
		return _status.keys()
	if player in _players:
		return [player]
	_errors.add("There is no player called %s. There are: %s." % [player, ", ".join(_players)])
	return []


func _begin_anew() -> void:
	for who: String in _players if _players else ([""] as Array[String]):
		_events[who] = []
		_status[who] = "playing"
		_ending[who] = ""


#region The conversation


func _play() -> void:
	# The launcher sets this together with Godot's own --fixed-fps. Then a frame is always 1/fps of game time, however
	# long the agent thinks and however slowly the machine draws.
	_fixed = OS.has_environment("PLAYTESTER_FIXED_FPS")
	if _fixed:
		_fps = maxf(1.0, OS.get_environment("PLAYTESTER_FIXED_FPS").to_float())
	_fast = OS.has_environment("PLAYTESTER_FAST")
	# In this mode Godot draws only when something changed, and we would wait for ever.
	OS.low_processor_usage_mode = false
	if DisplayServer.get_name() == "headless":
		# Without a screen the window is 64 by 64 pixels, and nearly the whole interface would lie outside.
		get_tree().root.size = Vector2i(
			ProjectSettings.get_setting("display/window/size/viewport_width", 1152),
			ProjectSettings.get_setting("display/window/size/viewport_height", 648)
		)

	if not _connect_to(OS.get_environment("PLAYTESTER_ADDRESS")):
		_quit("playtester: no answer at %s, so the game ends." % OS.get_environment("PLAYTESTER_ADDRESS"))
		return
	_step_started = Time.get_ticks_usec()
	await _run_frames(3)
	_controls = load(FOLDER + "controls.gd").new(self)
	_screen = load(FOLDER + "screen.gd").new(self)
	await _let_it_appear()
	_say_hello()

	while true:
		var request: Variant = _wait_for_request()
		if request == null:
			_quit("")
			return
		# JSON has only one kind of number, and the tester compares the id.
		var id: Variant = request.get("id")
		_pending = int(id) if id is float else id
		var answer: Dictionary = await _answer(request)
		answer["id"] = _pending
		_pending = null
		_send(answer)
		if request.get("op") == "quit":
			_quit("")
			return


func _connect_to(address: String) -> bool:
	var parts := address.rsplit(":", true, 1)
	if parts.size() != 2:
		return false
	_stream = StreamPeerTCP.new()
	if _stream.connect_to_host(parts[0].trim_prefix("[").trim_suffix("]"), parts[1].to_int()) != OK:
		return false
	var until := Time.get_ticks_msec() + int(CONNECT_SECONDS * 1000)
	while _stream.get_status() == StreamPeerTCP.STATUS_CONNECTING and Time.get_ticks_msec() < until:
		_stream.poll()
		OS.delay_msec(2)
	if _stream.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		return false
	_stream.set_no_delay(true)
	return true


func _say_hello() -> void:
	var can := ["state"]
	if _reset.is_valid():
		can.append("reset")
		if _reset.get_argument_count() > 0:
			can.append("seed")
	if _shows_pictures():
		can.append_array(["screenshot", "frames"])
	if _players:
		can.append("together")
	var version := Engine.get_version_info()
	# For several players this is the list of all. What each of them has comes with their first look.
	var list := _action_list("")
	for who: String in _status:
		_told[who] = JSON.stringify(list)
	_greeted = true
	var text := about if about != "" else str(ProjectSettings.get_setting("application/config/description", ""))
	var hello := {
		"op": "hello",
		"protocol": PROTOCOL,
		"token": OS.get_environment("PLAYTESTER_TOKEN"),
		"game": str(ProjectSettings.get_setting("application/config/name", "A Godot game")),
		"version": str(ProjectSettings.get_setting("application/config/version", "")),
		"engine": "godot %d.%d.%d" % [version.major, version.minor, version.patch],
		"adapter": VERSION,
		"about": text,
		"actions": list,
		"can": can,
	}
	if _players:
		hello["players"] = _players
	_send(hello)


func _shows_pictures() -> bool:
	return pictures and _screen.can_draw()


func _answer(request: Dictionary) -> Dictionary:
	var picture: bool = request.get("screenshot") == true
	_together = request.get("together") is Dictionary
	_asking = str(request.get("player", _players[0] if _players else ""))
	if not _status.has(_asking):
		return {"ok": false, "error": "There is no player called %s." % _asking}
	match request.get("op"):
		"quit":
			return {"ok": true}
		"observe":
			return _observation(_asking, picture)
		"reset":
			if not _reset.is_valid():
				return _refusal(_asking, "This game cannot start again by itself.")
			await _start_again(request.get("seed"))
			return _observation(_asking, picture)
		"act":
			if _together:
				return {"ok": true, "players": await _act(request.together, picture)}
			var wanted := int(request.get("frames", 0)) if _shows_pictures() else 0
			_film_count = wanted
			_film = []
			_film_every = 3
			_film_frame = 0
			var seen: Dictionary = (await _act({_asking: request}, picture))[_asking]
			_film_count = 0
			if wanted > 0 and seen.ok:
				seen["frames"] = _screen.choose(_film, wanted)
			_film = []
			return seen
	return _refusal(_asking, "This game does not know the request \"%s\"." % request.get("op"))


func _refusal(player: String, reason: String) -> Dictionary:
	var answer := {"ok": false, "status": _status[player], "error": reason}
	var problems: Array = _errors.take()
	if problems:
		answer["problems"] = problems
	return answer


func _observation(player: String, picture: bool) -> Dictionary:
	var texts: Array[String] = []
	var described := false
	for function in _describers.duplicate():
		if function.is_valid():
			described = true
			texts.append(str(function.call(player) if _players and function.get_argument_count() > 0 else function.call()))
		else:
			_describers.erase(function)
	if not described:
		texts.append(_screen.read())
	if _status[player] != "playing" and _ending[player] != "":
		texts.append(_ending[player])

	var scene := get_tree().current_scene
	var hidden := {"scene": scene.scene_file_path if scene else ""}
	for function in _states.duplicate():
		if not function.is_valid():
			_states.erase(function)
			continue
		var more: Variant = function.call()
		if more is Dictionary:
			hidden.merge(more, true)

	var seen := {
		"ok": true,
		"status": _status[player],
		"text": "\n".join(texts.filter(func(text: String) -> bool: return text != "")),
		"events": _events[player].duplicate(),
		"time": snappedf(_time, 0.001),
		"state": hidden,
	}
	_events[player].clear()
	if _players and _turn.is_valid():
		seen["turn"] = _whose_turn()
	var list := _action_list(player)
	var now := JSON.stringify(list)
	if now != _told.get(player):
		_told[player] = now
		seen["actions"] = list
	if picture and _shows_pictures():
		var shot: String = _screen.picture()
		if shot != "":
			seen["screenshot"] = shot
	seen["problems"] = _errors.take()
	return seen


func _whose_turn() -> Array:
	var who: Variant = _turn.call()
	return Array(who).map(str) if who is Array or who is PackedStringArray else [str(who)]


func _start_again(chosen_seed: Variant) -> void:
	_begin_anew()
	if chosen_seed != null:
		seed(int(chosen_seed))
	var arguments := []
	if _reset.get_argument_count() > 0:
		arguments.append(int(chosen_seed) if chosen_seed != null else randi() & 0x7FFFFFFF)
	await _pump([_call_game.bind(_reset, arguments)])
	_at_rest = false
	await _come_to_rest()
	await _let_it_appear()
	_time = 0.0
	# The tester goes back to the list of the hello, so tell it what is true now.
	_told.clear()


#endregion

#region Actions


## What this player can do now. For "" in a game of several: what anybody can do.
func _action_list(player: String) -> Array:
	var list := []
	for name: String in _actions.keys():
		var entry: Dictionary = _actions[name]
		if not entry.function.is_valid():
			_actions.erase(name)
			continue
		if not _has_action(player, entry):
			continue
		var described := {"name": name, "description": entry.description}
		if entry.arguments:
			described["arguments"] = _schema(entry.arguments)
		list.append(described)
	if list.is_empty() or _wanted_controls != null:
		for control: Dictionary in _controls.list(_general_controls(), _inputs_of(player)):
			if not _actions.has(control.name):
				list.append(control)
	return list


func _has_action(player: String, entry: Dictionary) -> bool:
	return entry.only.is_empty() or player == "" or player in entry.only


## On one keyboard, the keys and the mouse belong to nobody in particular. So whoever has said which part of the Input Map
## is whose, gets only that and `wait`.
func _general_controls() -> Variant:
	return ["input", "wait"] if _wanted_controls == null and _own_inputs else _wanted_controls


## The part of the Input Map that is this player's, or null for all of it.
func _inputs_of(player: String) -> Variant:
	if _own_inputs.is_empty():
		return null
	if player != "":
		return _own_inputs[player]
	var all := []
	for names: Array in _own_inputs.values():
		all.append_array(names)
	return all


func _schema(arguments: Dictionary) -> Dictionary:
	var properties := {}
	var required := []
	for name: String in arguments:
		var rule: Variant = arguments[name]
		if rule is Dictionary:
			properties[name] = rule
		elif rule is int:
			properties[name] = {"type": _json_type(rule)}
		else:
			var choices := Array(rule)
			properties[name] = {"type": _json_type(typeof(choices[0]) if choices else TYPE_STRING), "enum": choices}
		if not (rule is Dictionary and rule.has("default")):
			required.append(name)
	return {"type": "object", "properties": properties, "required": required}


func _json_type(type: int) -> String:
	match type:
		TYPE_BOOL:
			return "boolean"
		TYPE_INT:
			return "integer"
		TYPE_FLOAT:
			return "number"
		TYPE_ARRAY:
			return "array"
	return "string"


## Everybody begins at the same moment, and time passes once, until the last one is done. `moves` holds a request for each
## player, and the answer an observation or a refusal for each.
func _act(moves: Dictionary, picture: bool) -> Dictionary:
	var answers := {}
	var who: Array[String] = []
	var jobs: Array[Callable] = []
	for player: String in moves:
		var why := ""
		if not _status.has(player):
			answers[player] = {"ok": false, "error": "There is no player called %s." % player}
			continue
		if _status[player] != "playing":
			why = "The game is over."
		elif _players and _turn.is_valid() and player not in _whose_turn():
			why = "It is not your turn."
		if why != "":
			answers[player] = _refusal(player, why)
			continue
		var arguments: Variant = moves[player].get("arguments")
		who.append(player)
		jobs.append(_do.bind(player, str(moves[player].get("name")), arguments if arguments is Dictionary else {}))
	var refused: Array = await _pump(jobs)
	# Whoever waits said for how long.
	var done := range(who.size()).filter(func(i: int) -> bool: return not refused[i])
	if done.any(func(i: int) -> bool: return moves[who[i]].get("name") != "wait" or _actions.has("wait")):
		await _come_to_rest()
	for i in who.size():
		answers[who[i]] = _refusal(who[i], refused[i]) if refused[i] else _observation(who[i], picture)
	return answers


## One action of one player. Returns why it was refused, or nothing.
func _do(player: String, name: String, arguments: Dictionary) -> String:
	if not _actions.has(name):
		for control: Dictionary in _action_list(player):
			if control.name == name:
				return await _controls.act(name, arguments, _inputs_of(player))
		return "There is no action called %s now." % name

	var entry: Dictionary = _actions[name]
	if not entry.function.is_valid() or not _has_action(player, entry):
		return "%s cannot be done now." % name
	var values := [player] if _players else []
	var rules: Dictionary = _schema(entry.arguments).properties
	for argument: String in rules:
		var rule: Dictionary = rules[argument]
		if not arguments.has(argument) and not rule.has("default"):
			return "%s needs the argument %s." % [name, argument]
		var value: Variant = arguments.get(argument, rule.get("default"))
		if rule.get("type") == "integer" and (value is float or value is int):
			value = int(value)
		if rule.has("enum") and not _is_choice(value, rule.enum):
			return "%s must be one of: %s." % [argument, ", ".join(rule.enum.map(str))]
		values.append(value)

	var result: Variant = await _call_game(entry.function, values)
	if result is Dictionary and result.has("playtester_refused"):
		return str(result.playtester_refused)
	if result is bool and not result:
		return "%s cannot be done now." % name
	if (result is String or result is StringName) and result != "":
		_events[player].append(str(result))
	return ""


func _call_game(function: Callable, arguments: Array) -> Variant:
	return await function.callv(arguments)


func _is_choice(value: Variant, choices: Array) -> bool:
	return choices.any(func(choice: Variant) -> bool: return str(choice) == str(value))


## Begins all of these at the same moment, and lets the game go on until each is done. Returns what they returned.
func _pump(jobs: Array[Callable]) -> Array:
	var results := []
	results.resize(jobs.size())
	var open := {}
	for i in jobs.size():
		open[i] = true
	for i in jobs.size():
		var begin := func() -> void:
			results[i] = await jobs[i].call()
			open.erase(i)
		begin.call()
	var left := LONGEST_ACTION
	while open and left > 0:
		var before := _time
		# Without a graphics card, draw only what somebody will see.
		await _run_frames(1, not _skip_drawing or _film_count > 0)
		left -= _time - before
		_ticked.emit(_time - before)
	if open:
		_errors.add("An action was still waiting for something after %d seconds." % LONGEST_ACTION)
	return results


#endregion

#region Time


## For an action that is being done: waits for some seconds of game time. Several actions may wait at once.
func run_seconds(seconds: float) -> void:
	if _fixed:
		for i in maxi(1, roundi(seconds * _fps)):
			await _ticked
		return
	# Without --fixed-fps a frame may last any time, so count the time and not the frames.
	var passed: float = await _ticked
	while passed < seconds - 0.004:
		passed += await _ticked


## A turn-based game stands still until somebody acts. Then the agent should see the move finished and not halfway: so if
## nothing moved before the action, wait until nothing moves again. In a game that never rests, only `settle` passes.
func _come_to_rest() -> void:
	if get_tree().current_scene != _scene:
		await _let_it_appear()
	var step := maxi(2, roundi(0.05 * _fps))
	if not _screen.can_draw():
		await _run_frames(maxi(2, roundi(settle * _fps)))
		return
	if not _at_rest:
		await _run_frames(1)
		var before: int = _screen.fingerprint()
		await _run_frames(maxi(step, roundi(settle * _fps)) - 1)
		_at_rest = _screen.fingerprint() == before
		return
	await _run_frames(2)
	var last: int = _screen.fingerprint()
	for i in roundi(2.0 * _fps / step):
		await _run_frames(step)
		var now: int = _screen.fingerprint()
		if now == last:
			return
		last = now
	_at_rest = false


## Many games fade in, or slide their menu in. A player does not count that as the start, and the agent should not meet
## half a menu. So a new scene first ends the animations that end by themselves, for three seconds at most.
func _let_it_appear() -> void:
	_scene = get_tree().current_scene
	for i in 30:
		if not _is_appearing() and not (_screen.can_draw() and _screen.is_empty()):
			return
		await _run_frames(roundi(0.1 * _fps))


func _is_appearing() -> bool:
	for tween in get_tree().get_processed_tweens():
		if tween.is_running() and tween.get_loops_left() >= 0:
			return true
	for player: AnimationPlayer in get_tree().root.find_children("*", "AnimationPlayer", true, false):
		if player.is_playing() and player.get_animation(player.current_animation).loop_mode == Animation.LOOP_NONE:
			return true
	return false


## Ends right after a frame was drawn, so what the agent sees is what is true. The game then stands still because
## nothing gives the control back to the engine: physics, timers, tweens and animations need no special care.
func _run_frames(count: int, draw_last := true) -> void:
	var frame := 0
	var passed := 0.0
	var last := false
	while not last:
		await get_tree().process_frame
		if _film_count > 0:
			_film_frame += 1
			if _film_frame % _film_every == 0:
				_keep_picture()
		frame += 1
		var step := 1.0 / _fps if _fixed else get_process_delta_time()
		passed += step
		_time += step
		# Without --fixed-fps a frame may last any time, so count the time and not the frames.
		last = frame >= count if _fixed else passed >= count / _fps - 0.004
		# Drawing 3D without a graphics card is slow. Then draw only what somebody will see.
		RenderingServer.render_loop_enabled = (last and draw_last) or not _skip_drawing or _film_count > 0
		_keep_pace()
	if draw_last and DisplayServer.window_can_draw():
		await RenderingServer.frame_post_draw


## With --fixed-fps the engine runs as fast as it can. Sound and `Time.get_ticks_msec()` still follow the real clock, so
## keep to it. PLAYTESTER_FAST leaves this out.
func _keep_pace() -> void:
	if not _fixed:
		return
	var step := int(1000000.0 / _fps)
	var spent := Time.get_ticks_usec() - _step_started
	if spent < step and not _fast:
		OS.delay_usec(step - spent)
	# One long frame is a level that loads. Many are a machine that cannot keep up.
	_late += clampi(spent - step, 0, 4 * step)
	if _late > 400_000 and _slowness < 2:
		_late = 0
		_slowness += 1
		_draw_less()
	_step_started = Time.get_ticks_usec()


## Without a graphics card, 3D takes a tenth of a second or more for each frame. Draw it coarser first. If that is not
## enough, draw only the frames that somebody will see.
func _draw_less() -> void:
	var root := get_tree().root
	if _slowness == 1 and root.get_camera_3d() != null:
		root.scaling_3d_scale = minf(root.scaling_3d_scale, 0.5)
		root.msaa_3d = Viewport.MSAA_DISABLED
		root.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	else:
		_slowness = 2
		_skip_drawing = true


func _keep_picture() -> void:
	_film.append(_screen.small_picture())
	if _film.size() >= 60:
		# A long action: keep every second picture, and take half as many from now on.
		_film = range(0, _film.size(), 2).map(func(i: int) -> Variant: return _film[i])
		_film_every *= 2


#endregion

#region The wire


## The game stands still in here. Returns null if there will be no other request.
func _wait_for_request() -> Variant:
	var started := Time.get_ticks_msec()
	# Music and sounds wait too, and with them everything that awaits their end.
	AudioServer.lock()
	var line := _read_line()
	AudioServer.unlock()
	var request: Variant = null
	while line != "":
		request = JSON.parse_string(line)
		if request is Dictionary:
			break
		_send({"id": null, "ok": false, "error": "That was no JSON object."})
		line = _read_line()
	_step_started = Time.get_ticks_usec()
	if not _fixed and line != "":
		_hide_pause((Time.get_ticks_msec() - started) / 1000.0)
	return request if line != "" else null


func _read_line() -> String:
	var looked_at := Time.get_ticks_msec()
	var searched := 0
	while not _leaving:
		var end := _received.find(10, searched)
		if end >= 0:
			var line := _received.slice(0, end).get_string_from_utf8().strip_edges()
			_received = _received.slice(end + 1)
			if line != "":
				return line
			searched = 0
			continue
		searched = _received.size()
		if searched > LARGEST_MESSAGE:
			return ""
		_stream.poll()
		if _stream.get_status() != StreamPeerTCP.STATUS_CONNECTED:
			return ""
		var waiting := _stream.get_available_bytes()
		if waiting > 0:
			_received.append_array(_stream.get_data(waiting)[1])
		else:
			OS.delay_msec(1)
			if Time.get_ticks_msec() - looked_at > 100:
				# Keeps the window alive on a desktop, and drops what the person types into it.
				looked_at = Time.get_ticks_msec()
				DisplayServer.force_process_and_drop_events()
	return ""


## Without --fixed-fps the next frame would last as long as the agent thought. Make it an ordinary one.
func _hide_pause(seconds: float) -> void:
	if seconds < 0.05:
		return
	var scale := Engine.time_scale
	var steps := Engine.max_physics_steps_per_frame
	Engine.time_scale = scale * clampf(1.0 / _fps / minf(seconds, 8.0 / Engine.physics_ticks_per_second), 0.01, 1.0)
	Engine.max_physics_steps_per_frame = 1
	var restore := func() -> void:
		Engine.time_scale = scale
		Engine.max_physics_steps_per_frame = steps
	get_tree().process_frame.connect(restore, CONNECT_ONE_SHOT)


func _send(message: Dictionary) -> void:
	_stream.put_data((JSON.stringify(_clean(message), "", false) + "\n").to_utf8_buffer())


## Godot writes some control characters, and numbers such as INF, in a way that is no JSON.
func _clean(value: Variant) -> Variant:
	if value is Dictionary:
		var clean := {}
		for key: Variant in value:
			clean[_clean(str(key))] = value[key] if key in ["screenshot", "frames"] else _clean(value[key])
		return clean
	if value is Array:
		return value.map(_clean)
	if value is String or value is StringName:
		return _control_characters.sub(value, " ", true)
	if value is float and not is_finite(value):
		return str(value)
	return value


func _quit(why: String) -> void:
	if why != "":
		printerr(why)
	_leaving = true
	get_tree().quit()


#endregion
