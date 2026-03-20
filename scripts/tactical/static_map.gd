class_name StaticMap
extends Node2D

## Renders a pre-composited TMX map and provides walkability + special tiles.

signal stairs_entered(target_map: String)

var map_name: String = ""
var map_width: int = 0
var map_height: int = 0
var walkability: Array = []
var player_spawn: Vector2i = Vector2i.ZERO
var stairs_pos: Vector2i = Vector2i(-1, -1)
var stairs_target: String = ""
var map_sprite: Sprite2D


func load_map(p_name: String) -> bool:
	map_name = p_name
	var json_path := "res://assets/maps/%s.json" % p_name
	var png_path := "res://assets/maps/%s.png" % p_name

	# Load JSON
	if not FileAccess.file_exists(json_path):
		push_error("StaticMap: JSON not found: %s" % json_path)
		return false
	var file := FileAccess.open(json_path, FileAccess.READ)
	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK:
		push_error("StaticMap: Failed to parse JSON: %s" % json_path)
		return false

	var data: Dictionary = json.data
	map_width = data.get("width", 20)
	map_height = data.get("height", 15)
	walkability = data.get("walkability", [])
	var spawn: Array = data.get("player_spawn", [map_width / 2, map_height / 2])
	player_spawn = Vector2i(int(spawn[0]), int(spawn[1]))

	if data.has("stairs"):
		var stairs: Dictionary = data["stairs"]
		var spos: Array = stairs.get("pos", [-1, -1])
		stairs_pos = Vector2i(int(spos[0]), int(spos[1]))
		stairs_target = stairs.get("target_map", "")

	# Load PNG as sprite
	if not ResourceLoader.exists(png_path):
		push_error("StaticMap: PNG not found: %s" % png_path)
		return false

	var texture: Texture2D = load(png_path)
	if map_sprite:
		map_sprite.queue_free()
	map_sprite = Sprite2D.new()
	map_sprite.texture = texture
	map_sprite.centered = false  # Top-left origin
	map_sprite.name = "MapSprite"
	add_child(map_sprite)

	# Draw stairs indicator
	if stairs_pos.x >= 0:
		var stairs_marker := _create_stairs_marker()
		stairs_marker.position = Vector2(
			stairs_pos.x * WorldConstants.TILE_WIDTH,
			stairs_pos.y * WorldConstants.TILE_HEIGHT
		)
		add_child(stairs_marker)

	print("[StaticMap] Loaded '%s' (%dx%d), spawn=%s, stairs=%s->%s" % [
		map_name, map_width, map_height, player_spawn, stairs_pos, stairs_target])
	return true


func is_walkable(tile_pos: Vector2i) -> bool:
	if tile_pos.x < 0 or tile_pos.x >= map_width:
		return false
	if tile_pos.y < 0 or tile_pos.y >= map_height:
		return false
	if tile_pos.y >= walkability.size():
		return false
	var row: Array = walkability[tile_pos.y]
	if tile_pos.x >= row.size():
		return false
	return int(row[tile_pos.x]) == 1


func is_stairs(tile_pos: Vector2i) -> bool:
	return tile_pos == stairs_pos and stairs_target != ""


func check_stairs(tile_pos: Vector2i) -> void:
	if is_stairs(tile_pos):
		stairs_entered.emit(stairs_target)


func get_pixel_center(tile_pos: Vector2i) -> Vector2:
	return Vector2(
		tile_pos.x * WorldConstants.TILE_WIDTH + WorldConstants.TILE_WIDTH / 2.0,
		tile_pos.y * WorldConstants.TILE_HEIGHT + WorldConstants.TILE_HEIGHT / 2.0
	)


func clear_map() -> void:
	for child in get_children():
		child.queue_free()
	map_sprite = null


func _create_stairs_marker() -> Node2D:
	# Simple pulsing yellow-green square to mark stairs
	var marker := Node2D.new()
	marker.name = "StairsMarker"
	var rect := ColorRect.new()
	rect.size = Vector2(WorldConstants.TILE_WIDTH - 2, WorldConstants.TILE_HEIGHT - 2)
	rect.position = Vector2(1, 1)
	rect.color = Color(0.2, 0.8, 0.2, 0.5)
	marker.add_child(rect)

	var label := Label.new()
	label.text = ">"
	label.add_theme_color_override("font_color", Color.WHITE)
	label.position = Vector2(3, -2)
	marker.add_child(label)

	return marker
