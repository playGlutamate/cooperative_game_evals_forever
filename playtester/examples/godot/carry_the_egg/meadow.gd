extends Node2D
## Two friends carry an egg on a cloth between them. Too far apart, the cloth tears. Too close, the egg rolls off. And
## there is a wall with one gap, too narrow to walk through side by side.

const SPEED := 150.0
const CLOSEST := 60.0
const FARTHEST := 190.0
const SECONDS := 40.0
const NEST := Vector2(880, 270)
const FIELD := Rect2(20, 60, 920, 460)
const WALLS: Array[Rect2] = [Rect2(470, 60, 40, 170), Rect2(470, 310, 40, 210)]
const COLORS := {"red": Color("ff6b5e"), "blue": Color("5ea2ff")}

var at := {}
var left := SECONDS
var ended := ""
var words := Label.new()


func _ready() -> void:
	words.position = Vector2(20, 12)
	add_child(words)
	begin()

	# From here on: what two agents need. The Dictionary says whose keys are whose.
	Playtester.about = (
		"Two friends carry an egg on a cloth to the nest on the right. The egg lies in the middle between you."
		+ " Too far apart, the cloth tears; too close together, the egg rolls off. The gauge at the top shows how close"
		+ " you are to either. If only one of you walks, the cloth tears within a second."
	)
	var keys := {}
	for who: String in COLORS:
		keys[who] = ["left", "right", "up", "down"].map(func(way: String) -> String: return "%s_%s" % [who, way])
	Playtester.players(keys)
	Playtester.describe(func(who: String) -> String: return "You are %s. %s" % [who, words.text])
	Playtester.on_reset(begin)
	Playtester.state(func() -> Dictionary: return {"red": at.red, "blue": at.blue, "apart": at.red.distance_to(at.blue)})


func begin() -> void:
	at = {"red": Vector2(80, 215), "blue": Vector2(80, 325)}
	left = SECONDS
	ended = ""


func _physics_process(delta: float) -> void:
	if ended != "":
		if Input.is_action_just_pressed("ui_accept"):
			begin()
		return
	left -= delta
	for who: String in at:
		var way := Input.get_vector(who + "_left", who + "_right", who + "_up", who + "_down")
		# First along, then across, so that nobody sticks to a wall.
		for step: Vector2 in [Vector2(way.x, 0), Vector2(0, way.y)]:
			var next: Vector2 = at[who] + step * SPEED * delta
			if FIELD.has_point(next) and not WALLS.any(func(wall: Rect2) -> bool: return wall.grow(12).has_point(next)):
				at[who] = next
	var egg := middle()
	var apart: float = at.red.distance_to(at.blue)
	if apart > FARTHEST:
		end("The cloth tore, and the egg fell.", false)
	elif apart < CLOSEST:
		end("You came too close, and the egg rolled off.", false)
	elif WALLS.any(func(wall: Rect2) -> bool: return wall.grow(8).has_point(egg)):
		end("The egg hit the wall.", false)
	elif left <= 0:
		end("The egg got cold.", false)
	elif egg.distance_to(NEST) < 40:
		end("The egg is in its nest.", true)
	var strain := "The cloth is tight!" if apart > 160 else "The cloth hangs low!" if apart < 80 else "The cloth is fine."
	words.text = ended + "  Enter: again" if ended else "%d s left    %s    Red: W A S D    Blue: arrow keys" % [ceili(left), strain]
	queue_redraw()


func middle() -> Vector2:
	return (at.red + at.blue) / 2


func end(text: String, good: bool) -> void:
	ended = text
	if good:
		Playtester.won(text)
	else:
		Playtester.lost(text)


func _draw() -> void:
	draw_rect(Rect2(0, 0, 960, 540), Color("24402f"))
	draw_rect(FIELD, Color("3f7049"))
	for wall in WALLS:
		draw_rect(wall, Color("77604a"))
	draw_circle(NEST, 40, Color("8a6a3c"))
	draw_circle(NEST, 26, Color("4d3a20"))
	var apart: float = at.red.distance_to(at.blue)
	var sag := Vector2(0, clampf((FARTHEST - apart) / 6, 0, 22))
	var egg := middle() + sag
	draw_polyline([at.red, egg, at.blue], Color("f3ead2") if apart < 160 else Color("ffb0a0"), 6)
	for who: String in at:
		draw_circle(at[who], 14, COLORS[who])
	draw_circle(egg - Vector2(0, 9), 9, Color("fff7dc"))
	for who: String in at:
		draw_string(ThemeDB.fallback_font, at[who] + Vector2(-16, -20), who)
	# The gauge: red at both ends, where the egg falls.
	var gauge := Rect2(720, 18, 220, 20)
	draw_rect(gauge, Color("d9534f"))
	draw_rect(gauge.grow_individual(-34, 0, -51, 0), Color("6fbf73"))
	var share := clampf((apart - CLOSEST) / (FARTHEST - CLOSEST), 0, 1)
	draw_rect(Rect2(gauge.position.x + share * gauge.size.x - 3, 13, 6, 30), Color.WHITE)
