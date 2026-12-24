extends RefCounted
## Collects the errors of the engine and of the game's scripts, for the report. Godot has told scripts about them since 4.5.
## With an older one they are only in the log, which the tester keeps as well.

const MOST := 50

# As text, because an older Godot would not even read a script that names the class Logger.
const LISTENER := """
extends Logger
var keep: Callable
func _log_error(function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool,
		error_type: int, script_backtraces: Array) -> void:
	if error_type == ERROR_TYPE_WARNING:
		return
	var place := "" if "GodotSharp" in file else "%s:%d in %s: " % [file, line, function]
	# Name the game's own line, not ours that called it. Errors in C# name theirs in the text.
	for trace in script_backtraces:
		for i in trace.get_frame_count():
			if not trace.get_frame_file(i).begins_with("res://addons/playtester/"):
				place = "%s:%d in %s: " % [trace.get_frame_file(i), trace.get_frame_line(i), trace.get_frame_function(i)]
				break
			place = ""
		if place != "":
			break
	keep.call(place + (rationale if rationale != "" else code))
"""

var _mutex := Mutex.new()
var _counts := {}
var _listener: Object


static func start() -> RefCounted:
	var errors: RefCounted = load("res://addons/playtester/errors.gd").new()
	errors._listen()
	return errors


func _listen() -> void:
	if not ClassDB.class_exists("Logger"):
		return
	var script := GDScript.new()
	script.source_code = LISTENER
	if script.reload() != OK:
		return
	_listener = script.new()
	_listener.set("keep", add)
	OS.call("add_logger", _listener)


## Errors come from any thread, and the same one often comes with every frame.
func add(text: String) -> void:
	_mutex.lock()
	if _counts.has(text) or _counts.size() < MOST:
		_counts[text] = _counts.get(text, 0) + 1
	_mutex.unlock()


func take() -> Array:
	_mutex.lock()
	var counts := _counts
	_counts = {}
	_mutex.unlock()
	var list := []
	for text: String in counts:
		list.append(text if counts[text] == 1 else "%s (%d times)" % [text, counts[text]])
	return list
