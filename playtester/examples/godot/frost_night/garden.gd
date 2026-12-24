extends Node2D
## Ten hours until sunrise. Frost creeps in from the edge of the garden, one step every fourth hour. A fire keeps the beds
## around it warm, but you can carry only three.

const SIZE := 7
const HOURS := 10
const NEEDED := 4
const FIRES := 3
const CELL := 80.0
const TOP := 120.0
const STEPS := {"up": Vector2i.UP, "down": Vector2i.DOWN, "left": Vector2i.LEFT, "right": Vector2i.RIGHT}

var you: Vector2i
var flowers: Array[Vector2i]
var fires: Array[Vector2i]
var frost: Array[Vector2i]
var hour: int
var carried: int
var message: String
var over: bool


func _ready() -> void:
	Playtester.about = (
		"It is a night of frost. Ice covers the edge of the garden after an hour, and creeps one bed further in every"
		+ " fourth hour. It kills the flowers it reaches. A fire melts the ice around it and keeps those eight beds free. You have %d fires. " % FIRES
		+ "Everything you do takes one hour. %d flowers must live until sunrise, in %d hours." % [NEEDED, HOURS]
	)
	Playtester.action("walk", "Walk one bed further", walk, {"direction": STEPS.keys()})
	Playtester.action("light_fire", "Light a fire on the bed where you stand", light_fire)
	Playtester.action("rest", "Do nothing for an hour", rest)
	Playtester.describe(describe)
	Playtester.on_reset(new_night)
	new_night(randi())


func new_night(chosen_seed: int) -> void:
	seed(chosen_seed)
	you = Vector2i(SIZE / 2, SIZE / 2)
	fires = []
	frost = []
	flowers = []
	while flowers.size() < 9:
		var bed := Vector2i(randi_range(1, SIZE - 2), randi_range(1, SIZE - 2))
		if bed not in flowers and bed != you:
			flowers.append(bed)
	hour = 0
	carried = FIRES
	over = false
	message = "The first frost lies on the wall."
	queue_redraw()


func walk(direction: String) -> Variant:
	var next: Vector2i = you + STEPS[direction]
	if not _is_inside(next):
		return Playtester.refuse("There is the garden wall.")
	if next in fires:
		return Playtester.refuse("A fire burns there.")
	you = next
	return _pass_an_hour()


func light_fire() -> Variant:
	if carried == 0:
		return Playtester.refuse("You have no wood left.")
	if you in flowers:
		return Playtester.refuse("That would burn the flower.")
	if you in fires:
		return Playtester.refuse("A fire burns here already.")
	carried -= 1
	fires.append(you)
	return _pass_an_hour()


func rest() -> String:
	return _pass_an_hour()


func _pass_an_hour() -> String:
	hour += 1
	var reached := frost.duplicate()
	for x in SIZE:
		for y in SIZE:
			var bed := Vector2i(x, y)
			var at_the_edge := x == 0 or y == 0 or x == SIZE - 1 or y == SIZE - 1
			var beside_ice := STEPS.values().any(func(step: Vector2i) -> bool: return bed + step in frost)
			if bed not in reached and (at_the_edge or (beside_ice and hour % 4 == 0)):
				reached.append(bed)
	frost.assign(reached.filter(func(bed: Vector2i) -> bool: return not _is_warm(bed)))
	var alive: Array[Vector2i] = []
	alive.assign(flowers.filter(func(bed: Vector2i) -> bool: return bed not in frost))
	var lost := flowers.size() - alive.size()
	flowers = alive
	message = "The ice creeps closer." if hour % 4 == 0 else "The night is quiet."
	if lost > 0:
		message = "The ice took %d flower%s." % [lost, "" if lost == 1 else "s"]
	queue_redraw()
	if flowers.size() < NEEDED:
		over = true
		message = "Too few flowers are left."
		Playtester.lost(message)
	elif hour >= HOURS:
		over = true
		message = "The sun rises on %d flowers." % flowers.size()
		Playtester.won(message)
	return message


func _is_inside(bed: Vector2i) -> bool:
	return Rect2i(0, 0, SIZE, SIZE).has_point(bed)


func _is_warm(bed: Vector2i) -> bool:
	return fires.any(func(fire: Vector2i) -> bool: return maxi(absi(fire.x - bed.x), absi(fire.y - bed.y)) <= 1)


func _warning() -> String:
	var left := (3 - hour % 4) if hour > 0 else 0
	return "The ice moves in this hour." if left == 0 else "Quiet for %d more hour%s, then the ice moves." % [left, "" if left == 1 else "s"]


func describe() -> String:
	var rows := PackedStringArray()
	for y in SIZE:
		var row := ""
		for x in SIZE:
			var bed := Vector2i(x, y)
			row += "@" if bed == you else "F" if bed in fires else "*" if bed in flowers else "#" if bed in frost else "."
		rows.append(row)
	return _warning() + "\n%d hours until sunrise. %d flowers live, %d are needed. Fires left: %d.\n%s\n@ you%s, * flower, F fire, # ice, . bare earth" % [
		HOURS - hour, flowers.size(), NEEDED, carried, "\n".join(rows), " (on a flower)" if you in flowers else ""]


# For a person


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.is_pressed():
		return
	if over:
		if event.is_action("ui_accept"):
			new_night(randi())
		return
	for direction: String in STEPS:
		if event.is_action("ui_" + direction):
			walk(direction)
	if event.is_action("ui_accept"):
		light_fire()
	elif event.is_action("ui_focus_next"):
		rest()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	draw_rect(Rect2(0, 0, 640, 720), Color("101a2b").lerp(Color("5b4a5e"), float(hour) / HOURS))
	draw_string(font, Vector2(40, 45), "%d hours until sunrise" % (HOURS - hour), HORIZONTAL_ALIGNMENT_LEFT, -1, 28)
	draw_string(font, Vector2(40, 75), "Flowers: %d of %d needed    Fires left: %d" % [flowers.size(), NEEDED, carried])
	draw_string(font, Vector2(40, 102), "%s %s" % [message, "" if over else _warning()], HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color("ffd9a0"))
	for x in SIZE:
		for y in SIZE:
			var bed := Vector2i(x, y)
			var place := Vector2(40 + x * CELL, TOP + y * CELL)
			var middle := place + Vector2(CELL, CELL) / 2
			var ground := Color("3a2c22")
			if bed in frost:
				ground = Color("a9d3ea")
			elif _is_warm(bed):
				ground = Color("6e4527")
			draw_rect(Rect2(place, Vector2(CELL - 4, CELL - 4)), ground)
			if bed in flowers:
				for i in 5:
					draw_circle(middle + Vector2.UP.rotated(i * TAU / 5) * 13, 9, Color("e86a92"))
				draw_circle(middle, 7, Color("ffe08a"))
			if bed in fires:
				draw_colored_polygon([middle + Vector2(-18, 20), middle + Vector2(0, -26), middle + Vector2(18, 20)], Color("ff8c32"))
				draw_colored_polygon([middle + Vector2(-9, 20), middle + Vector2(0, -6), middle + Vector2(9, 20)], Color("ffe08a"))
			if bed == you:
				draw_arc(middle, 32, 0, TAU, 32, Color.WHITE, 5)
	draw_string(font, Vector2(40, 708), "Arrows: walk    Enter: light a fire    Tab: rest", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(1, 1, 1, 0.6))
