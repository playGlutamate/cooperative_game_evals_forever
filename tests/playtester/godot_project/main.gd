extends Node2D
## Counts what reaches the game, and tells it in the hidden state.

var seen := {
	"frames": 0, "steps": 0, "timer": 0, "tween": 0.0, "jumps": 0, "jumps_in_physics": 0, "releases": 0, "fires": 0,
	"held": 0, "unbound": 0, "clicks": [], "button": 0, "scrolled": 0, "keys": [], "mouse": [0, 0], "longest": 0.0,
	"seed": -1, "drag": 0.0,
}
var button := Button.new()
var field := LineEdit.new()
var mover := ColorRect.new()


func _ready() -> void:
	var mode := OS.get_environment("RULER")
	if mode == "queue off":
		Input.use_accumulated_input = false
	button.text = "Press me"
	button.position = Vector2(300, 200)
	button.size = Vector2(120, 40)
	button.focus_mode = Control.FOCUS_NONE
	button.pressed.connect(func() -> void: seen.button += 1)
	add_child(button)
	field.position = Vector2(300, 300)
	field.size = Vector2(200, 40)
	field.placeholder_text = "Your name"
	add_child(field)
	mover.size = Vector2(20, 20)
	add_child(mover)
	var hidden := Label.new()
	hidden.text = "Nobody can read this"
	hidden.visible = false
	add_child(hidden)
	var timer := Timer.new()
	timer.wait_time = 0.1
	timer.autostart = true
	timer.timeout.connect(func() -> void: seen.timer += 1)
	add_child(timer)

	Playtester.state(func() -> Dictionary: return seen)
	if mode == "actions":
		offer()
	elif mode == "turns":
		take_turns()
	elif mode == "at once":
		act_at_once()


func offer() -> void:
	Playtester.about = "Measure things."
	Playtester.describe(func() -> String: return "You have jumped %d times." % seen.jumps)
	Playtester.on_reset(func(chosen: int) -> void: seen.seed = chosen)
	Playtester.action("add", "Add a number", func(count: int, way: String) -> String:
		seen.steps_at_add = seen.steps
		return "added %d %s" % [count, way], {"count": TYPE_INT, "way": ["up", "down"]})
	Playtester.action("slide", "Slide", func() -> void:
		var tween := create_tween()
		tween.tween_property(mover, "position:x", 400.0, 0.5)
		await tween.finished
		Playtester.event("arrived at %d" % mover.position.x))
	Playtester.action("wall", "Walk into a wall", func() -> Variant: return Playtester.refuse("There is a wall."))
	Playtester.action("break", "Break something", func() -> void:
		var nothing: Node = null
		nothing.queue_free())
	Playtester.action("shop", "Open the shop", func() -> void:
		Playtester.remove_action("shop")
		Playtester.action("buy", "Buy a hat", func() -> void: pass))
	Playtester.action("odd", "Say odd things", func() -> String:
		seen["odd"] = [INF, NAN, Vector2i(1, 2), {3: "three"}]
		return "one\vtwo \u0001 \\v \"ä\" 🌱\tend")
	Playtester.action("win", "Win", func() -> void: Playtester.won("You did it."))
	Playtester.action("leave", "Leave the game", func() -> void: get_tree().quit())


## A duel in turns: whoever says ten wins. Only ann can peek.
func take_turns() -> void:
	seen.number = 0
	seen.now = "ann"
	Playtester.pictures = false
	Playtester.players(["ann", "bob"])
	Playtester.turn(func() -> String: return seen.now)
	Playtester.describe(func(who: String) -> String: return "%s sees %d" % [who, seen.number])
	Playtester.action("say", "Go on by so many", func(who: String, by: int) -> String:
		seen.number += by
		seen.now = "bob" if who == "ann" else "ann"
		Playtester.event("a whisper", seen.now)
		if seen.number >= 10:
			Playtester.won("", who)
			Playtester.lost("Too slow.", seen.now)
		return "%s said %d" % [who, seen.number], {"by": TYPE_INT})
	Playtester.action("peek", "Look ahead", func(_who: String) -> void: pass, {}, ["ann"])
	Playtester.on_reset(func() -> void:
		seen.number = 0
		seen.now = "ann")


## Both move at the same moment, one of them for longer.
func act_at_once() -> void:
	Playtester.players(["ann", "bob"])
	Playtester.action("run", "Run for some seconds", func(who: String, seconds: float) -> Variant:
		if seconds > 5:
			return Playtester.refuse("Too far.")
		seen[who + "_began"] = seen.steps
		await get_tree().create_timer(seconds).timeout
		seen[who + "_ended"] = seen.steps
		return "%s ran" % who, {"seconds": TYPE_FLOAT})


func _process(delta: float) -> void:
	seen.frames += 1
	seen.longest = maxf(seen.longest, delta)
	seen.jumps += int(Input.is_action_just_pressed("jump"))
	seen.releases += int(Input.is_action_just_released("jump"))
	seen.unbound += int(Input.is_action_just_pressed("unbound"))
	seen.held += int(Input.is_key_pressed(KEY_SPACE))
	var place := get_global_mouse_position()
	seen.mouse = [roundi(place.x), roundi(place.y)]


func _physics_process(_delta: float) -> void:
	seen.steps += 1
	seen.jumps_in_physics += int(Input.is_action_just_pressed("jump"))


func _input(event: InputEvent) -> void:
	event = make_input_local(event)
	if event.is_action_pressed("fire"):
		seen.fires += 1
	if event is InputEventKey and event.pressed:
		seen.keys.append(OS.get_keycode_string(event.get_keycode_with_modifiers()))
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			seen.scrolled += 1
		elif event.button_index == MOUSE_BUTTON_LEFT:
			seen.clicks.append([roundi(event.position.x), roundi(event.position.y)])
	elif event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		seen.drag += event.relative.x
