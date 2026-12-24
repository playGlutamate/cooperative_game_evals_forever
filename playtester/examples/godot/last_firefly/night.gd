extends Node2D
## Your light goes out unless you catch the drops of moonlight. A bat hunts by your light: the brighter you are, the
## faster it finds you.

const FIELD := Rect2(0, 0, 960, 540)
const NEEDED := 8
const SPEED := 260.0

var you := FIELD.get_center()
var pull := Vector2.ZERO
var bat := Vector2(60, 60)
var bat_pull := Vector2.ZERO
var drop := Vector2.ZERO
var light := 1.0
var caught := 0
var ended := ""
var clock := 0.0


func _ready() -> void:
	# These three calls are all that an agent needs beside the Input Map.
	Playtester.about = "You are the last firefly. Catch %d drops of moonlight before your light goes out. The bat eats you." % NEEDED
	Playtester.state(func() -> Dictionary: return {"light": light, "caught": caught, "bat_distance": you.distance_to(bat)})
	var label := Label.new()
	label.name = "Score"
	label.position = Vector2(20, 12)
	add_child(label)
	_new_drop()


func _physics_process(delta: float) -> void:
	if ended != "":
		if Input.is_action_just_pressed("ui_accept"):
			get_tree().reload_current_scene()
		return
	clock += delta
	var wish := Input.get_vector("fly_left", "fly_right", "fly_up", "fly_down")
	pull = pull.lerp(wish * SPEED, 1.0 - exp(-6.0 * delta))
	you = (you + pull * delta).clamp(FIELD.position + Vector2(15, 15), FIELD.end - Vector2(15, 15))
	bat_pull = bat_pull.lerp(bat.direction_to(you) * (90.0 + 80.0 * light), 1.0 - exp(-1.5 * delta))
	bat += bat_pull * delta
	light = maxf(0.0, light - delta / 14.0)
	if you.distance_to(drop) < 28:
		caught += 1
		light = minf(1.0, light + 0.45)
		Playtester.event("caught a drop of moonlight")
		_new_drop()
	if caught >= NEEDED:
		_end("You shine until morning.")
		Playtester.won(ended)
	elif you.distance_to(bat) < 24:
		_end("The bat has eaten you.")
		Playtester.lost(ended)
	elif light == 0.0:
		_end("Your light went out.")
		Playtester.lost(ended)
	$Score.text = "Moonlight: %d of %d    Light: %d%%" % [caught, NEEDED, roundi(light * 100)]
	queue_redraw()


func _end(text: String) -> void:
	ended = text
	var label := Label.new()
	label.text = text + "\nEnter: again"
	label.position = Vector2(380, 240)
	add_child(label)


func _new_drop() -> void:
	var old := drop
	while drop.distance_to(old) < 200 or drop.distance_to(you) < 200:
		drop = Vector2(randf_range(50, 910), randf_range(70, 490))


func _draw() -> void:
	draw_rect(FIELD, Color("0b1020"))
	for i in 40:
		draw_circle(Vector2(fposmod(i * 397.0, 960), fposmod(i * 211.0, 540)), 1.5, Color(1, 1, 1, 0.25))
	for ring in 6:
		draw_circle(you, (40 + 130 * light) * (1 - ring / 6.0), Color(1, 0.85, 0.4, 0.05 + 0.02 * ring))
	draw_circle(drop, 22 + 4 * sin(clock * 5), Color(0.6, 0.85, 1, 0.25))
	draw_circle(drop, 10, Color("cfeaff"))
	draw_circle(you, 9, Color("ffe07a").lerp(Color("5c5236"), 1 - light))
	var flap := 12 * sin(clock * 18)
	for side: float in [-1.0, 1.0]:
		draw_colored_polygon([bat, bat + Vector2(side * 32, -14 + flap), bat + Vector2(side * 22, 12)], Color("7a4a8c"))
	draw_circle(bat, 9, Color("a06ab4"))
