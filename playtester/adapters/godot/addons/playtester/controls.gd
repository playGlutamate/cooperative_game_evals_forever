extends RefCounted
## Presses the game's own Input Map, keys, mouse and gamepad, as a person would: with real events that go through the
## engine's usual way in, so that `_input`, `_unhandled_input`, buttons and `Input.is_action_pressed` all notice them.
## Names and arguments are those of the protocol, the same ones in every engine.

const HOLD := 0.1
const LONGEST := 10.0

const KEYS := {
	"up": KEY_UP, "down": KEY_DOWN, "left": KEY_LEFT, "right": KEY_RIGHT, "space": KEY_SPACE, "enter": KEY_ENTER,
	"escape": KEY_ESCAPE, "tab": KEY_TAB, "backspace": KEY_BACKSPACE, "delete": KEY_DELETE, "insert": KEY_INSERT,
	"home": KEY_HOME, "end": KEY_END, "page_up": KEY_PAGEUP, "page_down": KEY_PAGEDOWN, "shift": KEY_SHIFT,
	"ctrl": KEY_CTRL, "alt": KEY_ALT, "right_shift": KEY_SHIFT, "right_ctrl": KEY_CTRL, "right_alt": KEY_ALT,
	"f1": KEY_F1, "f2": KEY_F2, "f3": KEY_F3, "f4": KEY_F4, "f5": KEY_F5, "f6": KEY_F6, "f7": KEY_F7, "f8": KEY_F8,
	"f9": KEY_F9, "f10": KEY_F10, "f11": KEY_F11, "f12": KEY_F12,
}
const MOUSE := {"left": MOUSE_BUTTON_LEFT, "right": MOUSE_BUTTON_RIGHT, "middle": MOUSE_BUTTON_MIDDLE}
const PAD := {
	"a": JOY_BUTTON_A, "b": JOY_BUTTON_B, "x": JOY_BUTTON_X, "y": JOY_BUTTON_Y, "lb": JOY_BUTTON_LEFT_SHOULDER,
	"rb": JOY_BUTTON_RIGHT_SHOULDER, "back": JOY_BUTTON_BACK, "start": JOY_BUTTON_START,
	"left_stick": JOY_BUTTON_LEFT_STICK, "right_stick": JOY_BUTTON_RIGHT_STICK, "dpad_up": JOY_BUTTON_DPAD_UP,
	"dpad_down": JOY_BUTTON_DPAD_DOWN, "dpad_left": JOY_BUTTON_DPAD_LEFT, "dpad_right": JOY_BUTTON_DPAD_RIGHT,
}
const TRIGGERS := {"lt": JOY_AXIS_TRIGGER_LEFT, "rt": JOY_AXIS_TRIGGER_RIGHT}
const SECONDS := {"type": "number", "minimum": 0.02, "maximum": LONGEST, "default": HOLD, "description": "How long it is held, in game time"}
const NUMBER := {"type": "number"}
const NOTCHES := {"type": "integer", "minimum": -20, "maximum": 20, "default": 0}

# Their `maximum` is the size of the picture.
var _across := {"type": "number", "minimum": 0}
var _downward := {"type": "number", "minimum": 0}
var _playtester: Node
var _inputs := {}
var _input_words := {}
var _fitting: Array[String] = []
var _descriptions := {}
var _mouse := Vector2.ZERO
var _held := 0


func _init(playtester: Node) -> void:
	_playtester = playtester
	_look_at_the_game()


#region What fits this game


## `inputs` names the part of the Input Map that one of several players has, or is null for all of it.
func list(wanted: Variant, inputs: Variant = null) -> Array:
	var all := []
	# The picture may change its size with the window.
	var size: Vector2 = _playtester._screen.picture_size()
	for axis: Array in [[_across, size.x], [_downward, size.y]]:
		axis[0]["maximum"] = int(axis[1]) - 1
	var names: Array = _fitting if wanted == null else wanted
	for name in names:
		if name == "look" and wanted == null and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
			continue
		if name == "input" and inputs != null:
			all.append(_describe_input(inputs))
		elif _descriptions.has(str(name)):
			all.append(_descriptions[str(name)])
	return all


## Reads the game's scripts and scenes once, only to leave out controls that cannot do anything here. In an exported
## build they are compiled and say nothing, so there everything is offered.
func _look_at_the_game() -> void:
	var source := _read_source("res://", [0])
	var known := source != ""
	var mentions := func(pattern: String) -> bool:
		return not known or RegEx.create_from_string(pattern).search(source) != null

	var buttons_needed := false
	for action: StringName in InputMap.get_actions():
		var name := str(action)
		if name.begins_with("spatial_editor/") or (name.begins_with("ui_") and not (known and _is_word(source, name))):
			continue
		var events := InputMap.action_get_events(action)
		_inputs[name] = _best_event(events)
		_input_words[name] = "%s (%s)" % [name, _describe(events)]
		if events and events.all(func(event: InputEvent) -> bool: return event is InputEventJoypadButton or event is InputEventJoypadMotion):
			buttons_needed = true

	if _inputs:
		_fitting.append("input")
		_descriptions["input"] = _describe_input(_inputs.keys())
	var keys := _keys_in(source)
	_offer("press", "Hold one or more keys of the keyboard together, then let go.%s" % (" The game knows these: %s." % ", ".join(keys) if keys else ""), {
		"keys": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "Such as a, 1, up, space, enter, escape, shift"},
		"seconds": SECONDS,
	}, ["keys"])
	var place := {"x": _across, "y": _downward}
	var button := {"type": "string", "enum": MOUSE.keys(), "default": "left"}
	_offer("click", "Click at a place, in pixels of the last picture from its top left corner.", place.merged({
		"button": button, "double": {"type": "boolean", "default": false}, "seconds": SECONDS}), ["x", "y"])
	if mentions.call("mouse_position|InputEventMouse|mouse_entered|_make_custom_tooltip|tooltip_text"):
		_offer("move_mouse", "Move the mouse to a place, in pixels of the last picture.", place, ["x", "y"])
	if mentions.call("(?i)drag|InputEventMouseMotion|is_mouse_button_pressed|H?V?Slider|ScrollBar"):
		_offer("drag", "Press the mouse at one place, move it to another and let go there.", place.merged({
			"to_x": _across, "to_y": _downward, "button": button, "seconds": SECONDS}), ["x", "y", "to_x", "to_y"])
	if mentions.call("WHEEL|ScrollContainer|ItemList|\"Tree\"|InputEventPanGesture|WheelUp"):
		_offer("scroll", "Turn the mouse wheel at a place. `down` and `right` are notches, negative for up and left.",
			place.merged({"down": NOTCHES, "right": NOTCHES}), ["x", "y"])
	if mentions.call("LineEdit|TextEdit|CodeEdit|\\.unicode|\\.Unicode"):
		_offer("type_text", "Type text into the field that has the focus. Click on the field first.", {"text": {"type": "string"}}, ["text"])
	if mentions.call("MOUSE_MODE_CAPTURED|MouseModeEnum\\.Captured|mouse_mode = 2"):
		_offer("look", "Turn the view, as with a mouse that is moved by that many pixels.", {
			"right": {"type": "number", "minimum": -2000, "maximum": 2000, "description": "Negative turns left"},
			"down": {"type": "number", "minimum": -2000, "maximum": 2000, "description": "Negative turns up"}}, ["right", "down"])
	var stick := {"type": "array", "items": NUMBER, "minItems": 2, "maxItems": 2, "description": "[x, y] from -1 to 1, where up is +1"}
	_offer("gamepad", "Hold buttons and sticks of a gamepad, then let go.", {
		"buttons": {"type": "array", "items": {"type": "string", "enum": PAD.keys() + TRIGGERS.keys()}},
		"left": stick, "right": stick, "seconds": SECONDS}, [])
	if not buttons_needed:
		_fitting.erase("gamepad")
	_offer("wait", "Do nothing and let the game go on for some seconds.", {
		"seconds": {"type": "number", "minimum": 0.02, "maximum": LONGEST}}, ["seconds"])


func _describe_input(names: Array) -> Dictionary:
	var words := names.map(func(name: Variant) -> String: return _input_words.get(str(name), "%s (not in the Input Map)" % name))
	return {
		"name": "input",
		"description": (
			"Hold one or more of the game's own controls together, then let go: %s. " % ", ".join(words)
			+ "The game goes on meanwhile and stands still again afterwards."
		),
		"arguments": {
			"type": "object",
			"properties": {
				"actions": {"type": "array", "items": {"type": "string", "enum": names}, "minItems": 1},
				"seconds": SECONDS,
			},
			"required": ["actions"],
		},
	}


func _offer(name: String, description: String, properties: Dictionary, required: Array) -> void:
	_fitting.append(name)
	_descriptions[name] = {
		"name": name, "description": description,
		"arguments": {"type": "object", "properties": properties, "required": required},
	}


func _read_source(folder: String, count: Array) -> String:
	var parts := PackedStringArray()
	for file in DirAccess.get_files_at(folder):
		if file.get_extension() in ["gd", "cs", "tscn"] and count[0] < 4000:
			count[0] += 1
			var opened := FileAccess.open(folder.path_join(file), FileAccess.READ)
			if opened and opened.get_length() < 1_000_000:
				parts.append(opened.get_as_text())
	for inside in DirAccess.get_directories_at(folder):
		if not inside.begins_with(".") and not (folder == "res://" and inside == "addons"):
			parts.append(_read_source(folder.path_join(inside), count))
	return "\n".join(parts)


func _is_word(source: String, word: String) -> bool:
	return source.contains("\"%s\"" % word) or source.contains("'%s'" % word)


func _keys_in(source: String) -> Array[String]:
	var found: Array[String] = []
	for hit in RegEx.create_from_string("\\bKEY_([A-Z0-9_]+)\\b|\\bKey\\.([A-Z][A-Za-z0-9]*)\\b").search_all(source):
		var name := (hit.get_string(1) + hit.get_string(2)).to_lower().replace("pageup", "page_up").replace("pagedown", "page_down")
		if (KEYS.has(name) or name.length() == 1) and name not in found:
			found.append(name)
	return found


func _describe(events: Array[InputEvent]) -> String:
	var names: Array[String] = []
	for event in events:
		var name := ""
		if event is InputEventKey:
			name = OS.get_keycode_string(event.keycode if event.keycode else event.physical_keycode)
		elif event is InputEventMouseButton:
			name = "mouse " + str(MOUSE.find_key(event.button_index) if MOUSE.find_key(event.button_index) else event.button_index)
		if name != "" and name not in names:
			names.append(name)
	return " or ".join(names) if names else ("gamepad" if events else "no key")


## A key if there is one: that is what most games were tried with.
func _best_event(events: Array[InputEvent]) -> InputEvent:
	for kind: String in ["InputEventKey", "InputEventMouseButton", "InputEventJoypadButton", "InputEventJoypadMotion"]:
		for event in events:
			if event.is_class(kind):
				return event
	return null


#endregion

#region Doing it


## Returns why it cannot be done, or nothing.
func act(name: String, arguments: Dictionary, inputs: Variant = null) -> String:
	for needed: String in _descriptions[name].arguments.required:
		if not arguments.has(needed):
			return "%s needs the argument %s." % [name, needed]
	for given_name: String in arguments:
		var rule: Dictionary = _descriptions[name].arguments.properties.get(given_name, {})
		if rule.get("type") == "string" and rule.has("enum") and arguments[given_name] not in rule.enum:
			return "%s must be one of: %s." % [given_name, ", ".join(rule.enum)]
	for number: String in ["seconds", "x", "y", "to_x", "to_y", "down", "right"]:
		if arguments.has(number) and not (arguments[number] is float or arguments[number] is int) and name != "gamepad":
			return "%s must be a number." % number
	var given: Variant = arguments.get("seconds", 0.3 if name == "drag" else HOLD)
	if not (given is float or given is int):
		return "seconds must be a number."
	var seconds := clampf(given, 0.02, LONGEST)
	match name:
		"input":
			for one: Variant in _as_list(arguments.actions):
				if inputs != null and one not in inputs:
					return "%s is not yours. You have: %s." % [one, ", ".join(inputs)]
			return await _input(_as_list(arguments.actions), seconds)
		"press":
			return await _press(_as_list(arguments.keys), seconds)
		"click":
			return await _click(arguments, seconds)
		"move_mouse":
			return await _move(arguments)
		"drag":
			return await _drag(arguments, seconds)
		"scroll":
			return await _scroll(arguments)
		"type_text":
			return await _type(str(arguments.text))
		"look":
			return await _look(Vector2(arguments.right, arguments.down))
		"gamepad":
			return await _gamepad(arguments, seconds)
		"wait":
			await _playtester.run_seconds(seconds)
	return ""


func _as_list(value: Variant) -> Array:
	return value if value is Array else [value]


## Holds all of them, lets time pass, and lets go in the other order.
func _hold(events: Array[InputEvent], seconds: float) -> void:
	for event in events:
		_give(_with(event, true))
	await _playtester.run_seconds(seconds)
	events.reverse()
	for event in events:
		_give(_with(event, false))


func _with(event: InputEvent, pressed: bool) -> InputEvent:
	var copy: InputEvent = event.duplicate()
	if copy is InputEventJoypadMotion:
		copy.axis_value = event.axis_value if pressed else 0.0
	else:
		copy.pressed = pressed
	if copy is InputEventMouseButton:
		copy.position = _mouse
		copy.global_position = _mouse
		var bit: int = 1 << (copy.button_index - 1)
		_held = _held | bit if pressed else _held & ~bit
		copy.button_mask = _held
	return copy


## Godot reads events at the start of a frame, and `is_action_just_pressed` counts frames. So put them where the window
## puts its own, even if the game switched that queue off.
func _give(event: InputEvent) -> void:
	var queued := Input.use_accumulated_input
	Input.use_accumulated_input = true
	Input.parse_input_event(event)
	Input.use_accumulated_input = queued


func _input(names: Array, seconds: float) -> String:
	var events: Array[InputEvent] = []
	for name: Variant in names:
		if not _inputs.has(str(name)):
			return "There is no control called %s. There are: %s." % [name, ", ".join(_inputs.keys())]
		# The game may have changed its Input Map since then, in a settings menu for example.
		var bound: InputEvent = _best_event(InputMap.action_get_events(name)) if InputMap.has_action(name) else _inputs[str(name)]
		if bound == null:
			bound = InputEventAction.new()
			bound.action = name
			bound.strength = 1.0
		bound = bound.duplicate()
		bound.device = maxi(bound.device, 0)
		if bound is InputEventKey:
			if bound.keycode == KEY_NONE:
				bound.keycode = bound.physical_keycode
			elif bound.physical_keycode == KEY_NONE:
				bound.physical_keycode = bound.keycode
			bound.unicode = _unicode(bound.keycode)
		elif bound is InputEventJoypadMotion:
			bound.axis_value = signf(bound.axis_value) if bound.axis_value else 1.0
		events.append(bound)
	await _hold(events, seconds)
	return ""


func _press(names: Array, seconds: float) -> String:
	var events: Array[InputEvent] = []
	var words := names.map(func(name: Variant) -> String: return str(name))
	for name: String in words:
		var event := InputEventKey.new()
		var code := _key(name)
		if code == KEY_NONE:
			return "There is no key called %s." % name
		event.keycode = code
		event.physical_keycode = code
		event.unicode = name.unicode_at(0) if name.length() == 1 else _unicode(code)
		if name.begins_with("right_"):
			event.location = KEY_LOCATION_RIGHT
		event.shift_pressed = code != KEY_SHIFT and ("shift" in words or "right_shift" in words)
		event.ctrl_pressed = code != KEY_CTRL and ("ctrl" in words or "right_ctrl" in words)
		event.alt_pressed = code != KEY_ALT and ("alt" in words or "right_alt" in words)
		events.append(event)
	await _hold(events, seconds)
	return ""


func _key(name: String) -> Key:
	if KEYS.has(name):
		return KEYS[name]
	if name.length() == 1:
		return name.to_upper().unicode_at(0) as Key
	return KEY_NONE


func _unicode(code: Key) -> int:
	return String.chr(code).to_lower().unicode_at(0) if code >= 32 and code < 127 else 0


func _place(x: Variant, y: Variant) -> Vector2:
	return _playtester._screen.to_window(Vector2(x, y))


func _is_outside(x: Variant, y: Variant) -> String:
	var size: Vector2 = _playtester._screen.picture_size()
	if Rect2(Vector2.ZERO, size).has_point(Vector2(x, y)):
		return ""
	return "The place %d, %d is outside the picture, which is %d by %d pixels." % [x, y, size.x, size.y]


func _point_at(place: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = place
	event.global_position = place
	event.relative = place - _mouse
	event.screen_relative = event.relative
	event.button_mask = _held
	_mouse = place
	# `get_global_mouse_position()` asks the window system, so move the real pointer as well.
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		DisplayServer.warp_mouse(Vector2i(place))
	_give(event)


func _mouse_button(name: String) -> InputEventMouseButton:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE.get(name, MOUSE_BUTTON_LEFT)
	event.factor = 1.0
	return event


func _click(arguments: Dictionary, seconds: float) -> String:
	var outside := _is_outside(arguments.x, arguments.y)
	if outside != "":
		return outside
	_point_at(_place(arguments.x, arguments.y))
	# One frame for whatever lights up under the mouse. A 2D or 3D body notices the mouse with the next physics step.
	await _playtester.run_seconds(0.034)
	var event := _mouse_button(str(arguments.get("button", "left")))
	await _hold([event], seconds)
	if arguments.get("double") == true:
		await _playtester.run_seconds(0.05)
		event.double_click = true
		await _hold([event], 0.05)
	return ""


func _move(arguments: Dictionary) -> String:
	var outside := _is_outside(arguments.x, arguments.y)
	if outside == "":
		_point_at(_place(arguments.x, arguments.y))
		await _playtester.run_seconds(0.05)
	return outside


func _drag(arguments: Dictionary, seconds: float) -> String:
	for place: Array in [[arguments.x, arguments.y], [arguments.to_x, arguments.to_y]]:
		var outside := _is_outside(place[0], place[1])
		if outside != "":
			return outside
	var from := _place(arguments.x, arguments.y)
	var to := _place(arguments.to_x, arguments.to_y)
	_point_at(from)
	await _playtester.run_seconds(0.034)
	var event := _mouse_button(str(arguments.get("button", "left")))
	_give(_with(event, true))
	var steps := maxi(4, roundi(seconds * 30.0))
	for i in steps:
		await _playtester.run_seconds(seconds / steps)
		_point_at(from.lerp(to, float(i + 1) / steps))
	await _playtester.run_seconds(0.034)
	_give(_with(event, false))
	return ""


func _scroll(arguments: Dictionary) -> String:
	var outside := _is_outside(arguments.x, arguments.y)
	if outside != "":
		return outside
	_point_at(_place(arguments.x, arguments.y))
	await _playtester.run_seconds(0.034)
	for way: Array in [
		[arguments.get("down", 0), MOUSE_BUTTON_WHEEL_DOWN, MOUSE_BUTTON_WHEEL_UP],
		[arguments.get("right", 0), MOUSE_BUTTON_WHEEL_RIGHT, MOUSE_BUTTON_WHEEL_LEFT],
	]:
		var notches := clampi(roundi(way[0]), -50, 50)
		var event := InputEventMouseButton.new()
		event.button_index = way[1] if notches > 0 else way[2]
		event.factor = 1.0
		for i in absi(notches):
			await _hold([event], 0.017)
	return ""


func _type(text: String) -> String:
	for letter in text.left(500):
		var event := InputEventKey.new()
		event.keycode = KEY_ENTER if letter == "\n" else letter.to_upper().unicode_at(0) as Key
		event.physical_keycode = event.keycode
		event.unicode = 0 if letter == "\n" else letter.unicode_at(0)
		await _hold([event], 0.017)
	return ""


func _look(by: Vector2) -> String:
	# In steps, because a game may limit how far one event can turn.
	var steps := clampi(ceili(by.length() / 40.0), 1, 30)
	for i in steps:
		var event := InputEventMouseMotion.new()
		event.position = _mouse
		event.global_position = _mouse
		event.relative = by / steps
		event.screen_relative = event.relative
		_give(event)
		await _playtester.run_seconds(0.017)
	return ""


func _gamepad(arguments: Dictionary, seconds: float) -> String:
	var events: Array[InputEvent] = []
	for name: Variant in _as_list(arguments.get("buttons", [])):
		if PAD.has(name):
			var button := InputEventJoypadButton.new()
			button.button_index = PAD[name]
			button.pressure = 1.0
			events.append(button)
		elif TRIGGERS.has(name):
			events.append(_axis(TRIGGERS[name], 1.0))
		else:
			return "There is no gamepad button called %s." % name
	for stick: Array in [["left", JOY_AXIS_LEFT_X, JOY_AXIS_LEFT_Y], ["right", JOY_AXIS_RIGHT_X, JOY_AXIS_RIGHT_Y]]:
		var way: Variant = arguments.get(stick[0])
		if way is Array and way.size() == 2:
			events.append(_axis(stick[1], clampf(way[0], -1.0, 1.0)))
			events.append(_axis(stick[2], -clampf(way[1], -1.0, 1.0)))
	await _hold(events, seconds)
	return ""


func _axis(axis: JoyAxis, value: float) -> InputEventJoypadMotion:
	var event := InputEventJoypadMotion.new()
	event.axis = axis
	event.axis_value = value
	return event


#endregion
