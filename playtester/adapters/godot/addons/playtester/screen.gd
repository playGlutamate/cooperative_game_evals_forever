extends RefCounted
## What a player sees: pictures, and the text that the interface shows.

const LARGEST := 1280
## Pixel art is often drawn at 320 by 180. Models see little in that, so make it larger by a whole number.
const SMALLEST := 640
const MOST_LINES := 80
const HEAVY := 700_000

var _playtester: Node
var _photos := false
var _on_buttons := {}


func _init(playtester: Node) -> void:
	_playtester = playtester


func can_draw() -> bool:
	return DisplayServer.get_name() != "headless" and DisplayServer.window_can_draw()


#region Pictures


func _root() -> Window:
	return _playtester.get_tree().root


func _image() -> Image:
	return _root().get_texture().get_image()


## The size of a picture as it is sent.
func picture_size() -> Vector2:
	# Without a screen there is no picture, but places in the text still need a measure.
	return _scaled(Vector2(_root().get_texture().get_size()) if can_draw() else _root().get_visible_rect().size)


func _scaled(size: Vector2) -> Vector2:
	var longest := maxf(size.x, size.y)
	if longest > LARGEST:
		return (size * LARGEST / longest).round().max(Vector2.ONE)
	if longest < SMALLEST and longest > 0:
		return size * ceilf(SMALLEST / longest)
	return size


func picture() -> String:
	var image := _image()
	if image == null or image.is_empty():
		return ""
	_prepare(image, _scaled(image.get_size()))
	if not _photos:
		var exact := image.save_png_to_buffer()
		if exact.size() < HEAVY:
			return Marshalls.raw_to_base64(exact)
		_photos = true
	return Marshalls.raw_to_base64(image.save_jpg_to_buffer(0.85))


func _prepare(image: Image, size: Vector2) -> void:
	if _root().use_hdr_2d:
		image.convert(Image.FORMAT_RGBAH)
		image.linear_to_srgb()
	image.convert(Image.FORMAT_RGB8)
	if Vector2(image.get_size()) != size:
		var larger := size.x > image.get_width()
		image.resize(int(size.x), int(size.y), Image.INTERPOLATE_NEAREST if larger else Image.INTERPOLATE_BILINEAR)


func small_picture() -> Image:
	var image := _image()
	var size := Vector2(image.get_size())
	_prepare(image, _scaled(size) if maxf(size.x, size.y) <= SMALLEST else (size * SMALLEST / maxf(size.x, size.y)).round())
	return image


## That many pictures or fewer, evenly spread, oldest first.
func choose(film: Array, wanted: int) -> Array:
	var chosen := []
	var count := mini(wanted, film.size())
	for i in count:
		var image: Image = film[floori((i + 0.5) * film.size() / count)]
		chosen.append(Marshalls.raw_to_base64(image.save_jpg_to_buffer(0.8)))
	return chosen


## Whether the whole picture has one colour.
func is_empty() -> bool:
	var image := _image()
	if image == null or image.is_empty():
		return true
	image.convert(Image.FORMAT_RGB8)
	image.resize(64, 64, Image.INTERPOLATE_BILINEAR)
	var data := image.get_data()
	for i in data.size():
		if absi(data[i] - data[i % 3]) > 6:
			return false
	return true


## Two equal numbers mean that nothing moved.
func fingerprint() -> int:
	return hash(_image().get_data())


#endregion

#region Places


## From pixels of the picture to pixels of the window, whatever the project's stretch settings are.
func to_window(place: Vector2) -> Vector2:
	var visible := _root().get_visible_rect()
	return _root().get_final_transform() * (visible.position + place * visible.size / picture_size())


func _to_picture(place: Vector2) -> Vector2:
	var visible := _root().get_visible_rect()
	return (place - visible.position) * picture_size() / visible.size


## Where something is in the picture, also from inside a popup or a SubViewportContainer.
func _place_of(item: Control, inside: Vector2) -> Variant:
	var place := item.get_global_transform_with_canvas() * inside
	var viewport := item.get_viewport()
	while viewport != _root():
		if viewport is Window:
			if not viewport.is_embedded():
				return null
			place += Vector2(viewport.position)
			viewport = viewport.get_parent().get_viewport()
			continue
		var frame := viewport.get_parent() as SubViewportContainer
		if frame == null:
			return null
		if frame.stretch:
			place *= frame.stretch_shrink
		place = frame.get_global_transform_with_canvas() * place
		viewport = frame.get_viewport()
	return _to_picture(place)


#endregion

#region Text


## The text that the interface shows now, from top to bottom, with the place of everything that can be clicked.
func read() -> String:
	var found := []
	_on_buttons.clear()
	_walk(_root(), found)
	found = found.filter(func(entry: Array) -> bool: return entry.size() < 3 or not _on_buttons.has(entry[2]))
	found.sort_custom(func(a: Array, b: Array) -> bool:
		return a[0].y < b[0].y if absf(a[0].y - b[0].y) > 12.0 else a[0].x < b[0].x)
	var lines := PackedStringArray()
	for entry: Array in found.slice(0, MOST_LINES):
		lines.append(entry[1])
	if found.size() > MOST_LINES:
		lines.append("... and %d more" % (found.size() - MOST_LINES))
	return "\n".join(lines)


func _walk(node: Node, found: Array) -> void:
	if node is CanvasItem and (not node.visible or node.modulate.a < 0.05):
		return
	elif node is CanvasLayer and not node.visible:
		return
	elif node is Node3D and not node.visible:
		return
	elif node is Window and node != _root() and not node.visible:
		return
	if node is Control:
		_read_control(node, found)
	elif node is Label3D:
		var camera: Camera3D = node.get_viewport().get_camera_3d()
		if camera and camera.is_position_in_frustum(node.global_position) and node.text != "":
			found.append([_to_picture(camera.unproject_position(node.global_position)), _one_line(_shown(node, node.text))])
	elif node is PopupMenu:
		for i in node.item_count:
			if not node.is_item_separator(i):
				found.append([Vector2(node.position) + Vector2(0, i), "menu entry \"%s\"%s" % [node.get_item_text(i), " (disabled)" if node.is_item_disabled(i) else ""]])
	for child in node.get_children():
		_walk(child, found)


func _read_control(item: Control, found: Array) -> void:
	var words := ""
	var clickable := false
	if item is Label:
		words = _typed(_shown(item, item.text), item)
	elif item is RichTextLabel:
		words = _typed(item.get_parsed_text(), item)
	elif item is BaseButton:
		clickable = true
		words = _shown(item, item.text) if item is Button else ""
		if words == "":
			words = _label_on(item)
		if words == "":
			# Godot's own names for nodes made by code start with @ and say nothing.
			words = item.tooltip_text if item.tooltip_text != "" else str(item.name).lstrip("@")
		var kind := "box" if item is CheckBox or item is CheckButton else "button"
		words = "%s \"%s\"" % [kind, _one_line(words)]
		if item.toggle_mode:
			words += " (on)" if item.button_pressed else " (off)"
		if item.disabled:
			words += " (disabled)"
	elif item is LineEdit or item is TextEdit:
		clickable = true
		words = "field \"%s\"" % _one_line(item.text)
		if item.text == "" and item.placeholder_text != "":
			words = "empty field \"%s\"" % item.placeholder_text
	elif item is Slider:
		clickable = true
		words = "slider \"%s\" at %s of %s to %s" % [item.name, item.value, item.min_value, item.max_value]
	elif item is ProgressBar or item is TextureProgressBar:
		words = "bar \"%s\": %s of %s" % [item.name, snappedf(item.value, 0.1), item.max_value]
	elif item is ItemList:
		for i in item.item_count:
			var place: Variant = _place_of(item, item.get_item_rect(i).get_center())
			if place != null and _is_seen(item, item.get_item_rect(i).get_center()):
				found.append([place, "entry \"%s\" at %d, %d" % [item.get_item_text(i), place.x, place.y]])
	elif item is TabBar:
		for i in item.tab_count:
			var place: Variant = _place_of(item, item.get_tab_rect(i).get_center())
			if place != null:
				found.append([place, "tab \"%s\" at %d, %d%s" % [item.get_tab_title(i), place.x, place.y, " (open)" if i == item.current_tab else ""]])
	if words.strip_edges() == "" or not _is_seen(item, item.size / 2):
		return
	var middle: Vector2 = _place_of(item, item.size / 2)
	if clickable:
		words += " at %d, %d" % [middle.x, middle.y]
		if item.has_focus():
			words += " (selected)"
	found.append([middle, words if clickable else _one_line(words), item])


## Many games put a label on or beside a picture that can be clicked. Then that is its name.
func _label_on(button: Control) -> String:
	var area := button.get_global_rect()
	for other: Node in button.find_children("*", "Label", true, false) + button.get_parent().get_children():
		if other is Label and other.is_visible_in_tree() and other.text != "" and area.has_point(other.get_global_rect().get_center()):
			_on_buttons[other] = true
			return _shown(other, other.text)
	return ""


## A text that appears letter by letter is known only as far as it can be read.
func _typed(text: String, item: Control) -> String:
	return text if item.visible_characters < 0 else text.left(item.visible_characters)


func _shown(node: Node, text: String) -> String:
	return node.call("atr", text) if node.has_method("atr") else node.tr(text)


func _one_line(text: String) -> String:
	return " / ".join(Array(text.strip_edges().split("\n", false)).map(func(line: String) -> String: return line.strip_edges()))


## On the screen, and not scrolled away.
func _is_seen(item: Control, inside: Vector2) -> bool:
	var place: Variant = _place_of(item, inside)
	if place == null or not Rect2(Vector2.ZERO, picture_size()).has_point(place):
		return false
	var point := item.get_global_transform_with_canvas() * inside
	var parent := item.get_parent()
	while parent is Control:
		if parent.clip_contents and not Rect2(Vector2.ZERO, parent.size).has_point(parent.get_global_transform_with_canvas().affine_inverse() * point):
			return false
		parent = parent.get_parent()
	return true


#endregion
