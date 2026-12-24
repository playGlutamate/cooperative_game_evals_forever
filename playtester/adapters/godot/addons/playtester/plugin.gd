@tool
extends EditorPlugin
## For those who add the folder by hand and switch it on under Project > Project Settings > Plugins.
## `playtester init` writes the autoload itself, so it needs no plugin.


func _enable_plugin() -> void:
	if not ProjectSettings.has_setting("autoload/Playtester"):
		add_autoload_singleton("Playtester", "res://addons/playtester/playtester.gd")


func _disable_plugin() -> void:
	remove_autoload_singleton("Playtester")
