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

var _active := false
var _fps := 60.0
var _fixed := false
var _fast := false

var _stream: StreamPeerTCP
var _received := PackedByteArray()
var _control_characters := RegEx.create_from_string("[\\x{01}-\\x{08}\\x{0B}-\\x{1F}]")
var _pending: Variant = null
var _leaving := false

var _controls: RefCounted
var _screen: RefCounted
var _errors: Object

var _actions := {}
var _wanted_controls: Variant = null
var _describers: Array[Callable] = []
var _states: Array[Callable] = []
var _reset := Callable()
var _events: Array[String] = []
var _status := "playing"
var _ending := ""

var _time := 0.0
var _at_rest := false
var _scene: Node
var _told := ""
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
func action(name: String, description: String, function: Callable, arguments := {}) -> void:
	if _active:
		_actions[name] = {"description": description, "function": function, "arguments": arguments.duplicate(true)}


## Takes an action back.
func remove_action(name: String) -> void:
	_actions.erase(name)


## Which general controls the agent has beside your own actions, such as ["input", "click", "wait"]. Without this call it
## has all that fit the game as long as you offer no action, and none of them as soon as you offer one.
func controls(names: Array) -> void:
	_wanted_controls = names


## Gives a function that returns, as text, what a player can know now. It takes the place of the text that is read from
## the screen. Several nodes may each give one.
func describe(function: Callable) -> void:
	_add(_describers, function)


## Gives a function that returns a Dictionary for you and the report. The agent never sees it.
func state(function: Callable) -> void:
	_add(_states, function)


## Tells the agent about something that just happened, in one short sentence.
func event(text: String) -> void:
	if _active:
		_events.append(text)


## Gives the function that starts the game again from the beginning. If it takes an argument, it gets a seed. Without
## it the program is ended and started again, which always works and takes a little longer.
func on_reset(function: Callable) -> void:
	_reset = function


func won(text := "") -> void:
	_finish("won", text)


func lost(text := "") -> void:
	_finish("lost", text)


## For an end that is neither.
func over(text := "") -> void:
	_finish("over", text)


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
		_events.append("The game closed itself.")
		_send({"id": _pending, "ok": true, "status": _status if _status != "playing" else "over", "events": _events})
	_stream.disconnect_from_host()


func _add(list: Array[Callable], function: Callable) -> void:
	if _active and function not in list:
		list.append(function)


func _finish(status: String, text: String) -> void:
	if _active and _status == "playing":
		_status = status
		_ending = text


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
	if _screen.can_draw():
		can.append_array(["screenshot", "frames"])
	var version := Engine.get_version_info()
	var list := _action_list()
	_told = JSON.stringify(list)
	var text := about if about != "" else str(ProjectSettings.get_setting("application/config/description", ""))
	_send({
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
	})


func _answer(request: Dictionary) -> Dictionary:
	var picture: bool = request.get("screenshot") == true
	match request.get("op"):
		"quit":
			return {"ok": true}
		"observe":
			return _observation(picture)
		"reset":
			if not _reset.is_valid():
				return _refusal("This game cannot start again by itself.")
			await _start_again(request.get("seed"))
			return _observation(picture)
		"act":
			if _status != "playing":
				return _refusal("The game is over.")
			var arguments: Variant = request.get("arguments")
			_film_count = int(request.get("frames", 0)) if _screen.can_draw() else 0
			_film = []
			_film_every = 3
			_film_frame = 0
			var refused: String = await _act(
				str(request.get("name")), arguments if arguments is Dictionary else {}
			)
			var film := _film
			_film = []
			var wanted := _film_count
			_film_count = 0
			if refused != "":
				return _refusal(refused)
			var seen := _observation(picture)
			if wanted > 0:
				seen["frames"] = _screen.choose(film, wanted)
			return seen
	return _refusal("This game does not know the request \"%s\"." % request.get("op"))


func _refusal(reason: String) -> Dictionary:
	var answer := {"ok": false, "status": _status, "error": reason}
	var problems: Array = _errors.take()
	if problems:
		answer["problems"] = problems
	return answer


func _observation(picture: bool) -> Dictionary:
	var texts: Array[String] = []
	var described := false
	for function in _describers.duplicate():
		if function.is_valid():
			described = true
			texts.append(str(function.call()))
		else:
			_describers.erase(function)
	if not described:
		texts.append(_screen.read())
	if _status != "playing" and _ending != "":
		texts.append(_ending)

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
		"status": _status,
		"text": "\n".join(texts.filter(func(text: String) -> bool: return text != "")),
		"events": _events.duplicate(),
		"time": snappedf(_time, 0.001),
		"state": hidden,
	}
	_events.clear()
	var list := _action_list()
	var now := JSON.stringify(list)
	if now != _told:
		_told = now
		seen["actions"] = list
	if picture and _screen.can_draw():
		var shot: String = _screen.picture()
		if shot != "":
			seen["screenshot"] = shot
	seen["problems"] = _errors.take()
	return seen


func _start_again(chosen_seed: Variant) -> void:
	_status = "playing"
	_ending = ""
	_events.clear()
	if chosen_seed != null:
		seed(int(chosen_seed))
	var arguments := []
	if _reset.get_argument_count() > 0:
		arguments.append(int(chosen_seed) if chosen_seed != null else randi() & 0x7FFFFFFF)
	await _call_and_wait(_reset, arguments)
	_at_rest = false
	await _come_to_rest()
	await _let_it_appear()
	_time = 0.0
	# The tester goes back to the list of the hello, so tell it what is true now.
	_told = ""


#endregion

#region Actions


func _action_list() -> Array:
	var list := []
	for name: String in _actions.keys():
		var entry: Dictionary = _actions[name]
		if not entry.function.is_valid():
			_actions.erase(name)
			continue
		var described := {"name": name, "description": entry.description}
		if entry.arguments:
			described["arguments"] = _schema(entry.arguments)
		list.append(described)
	if list.is_empty() or _wanted_controls != null:
		for control: Dictionary in _controls.list(_wanted_controls):
			if not _actions.has(control.name):
				list.append(control)
	return list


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


## Returns why it was refused, or nothing.
func _act(name: String, arguments: Dictionary) -> String:
	if not _actions.has(name):
		for control: Dictionary in _action_list():
			if control.name == name:
				var refused: String = await _controls.act(name, arguments)
				# Whoever waits said for how long.
				if refused == "" and name != "wait":
					await _come_to_rest()
				return refused
		return "There is no action called %s now." % name

	var entry: Dictionary = _actions[name]
	if not entry.function.is_valid():
		return "%s cannot be done now." % name
	var values := []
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

	var result: Variant = await _call_and_wait(entry.function, values)
	if result is Dictionary and result.has("playtester_refused"):
		return str(result.playtester_refused)
	if result is bool and not result:
		return "%s cannot be done now." % name
	if (result is String or result is StringName) and result != "":
		_events.append(str(result))
	await _come_to_rest()
	return ""


func _is_choice(value: Variant, choices: Array) -> bool:
	return choices.any(func(choice: Variant) -> bool: return str(choice) == str(value))


## Calls a function of the game that may await something, and lets the game go on until it is done.
func _call_and_wait(function: Callable, arguments: Array) -> Variant:
	var outcome := {"done": false, "value": null}
	var call_it := func() -> void:
		outcome.value = await function.callv(arguments)
		outcome.done = true
	call_it.call()
	var left := int(LONGEST_ACTION * _fps)
	while not outcome.done and left > 0:
		await _run_frames(1)
		left -= 1
	if not outcome.done:
		_errors.add("%s was still waiting for something after %d seconds." % [function.get_method(), LONGEST_ACTION])
	return outcome.value


#endregion

#region Time


## Lets the game go on for some seconds of its own time.
func run_seconds(seconds: float) -> void:
	await _run_frames(maxi(1, roundi(seconds * _fps)))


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
		await run_seconds(0.1)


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
func _run_frames(count: int) -> void:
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
		RenderingServer.render_loop_enabled = last or not _skip_drawing or _film_count > 0
		_keep_pace()
	if DisplayServer.window_can_draw():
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
