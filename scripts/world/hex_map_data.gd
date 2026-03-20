class_name HexMapData
extends RefCounted

## Storage for the strategic hex map (~1,700 hexes at 50x34).
## Loaded from hex_terrain.json at startup — not procedurally generated.

# Per-hex state
class HexState:
	var terrain: WorldConstants.TileType
	var has_road: bool = false
	var has_river: bool = false
	var has_settlement: bool = false
	var region_name: String = ""
	var explored: bool = false

	func _init(t: WorldConstants.TileType = WorldConstants.TileType.GRASS) -> void:
		terrain = t

# hex_grid[Vector2i(col, row)] -> HexState
var hex_grid: Dictionary = {}

signal hex_updated(coord: Vector2i)

func load_from_json(path: String) -> bool:
	if not FileAccess.file_exists(path):
		push_warning("HexMapData: file not found: " + path)
		return false

	var file := FileAccess.open(path, FileAccess.READ)
	var json := JSON.new()
	var err := json.parse(file.get_as_text())
	file.close()
	if err != OK:
		push_error("HexMapData: JSON parse error: " + json.get_error_message())
		return false

	var data: Dictionary = json.data
	var terrain_dict: Dictionary = data.get("terrain", {})

	hex_grid.clear()
	for key: String in terrain_dict:
		var parts := key.split(",")
		if parts.size() != 2:
			continue
		var col := int(parts[0])
		var row := int(parts[1])
		var tile_type := int(terrain_dict[key])
		var state := HexState.new(tile_type as WorldConstants.TileType)
		hex_grid[Vector2i(col, row)] = state

	print("HexMapData: loaded %d hexes" % hex_grid.size())
	return true

func get_hex(col: int, row: int) -> HexState:
	var coord := Vector2i(col, row)
	if hex_grid.has(coord):
		return hex_grid[coord]
	return null

func get_hex_v(coord: Vector2i) -> HexState:
	if hex_grid.has(coord):
		return hex_grid[coord]
	return null

func set_hex_explored(col: int, row: int, explored: bool = true) -> void:
	var state := get_hex(col, row)
	if state:
		state.explored = explored
		hex_updated.emit(Vector2i(col, row))

func get_terrain(col: int, row: int) -> WorldConstants.TileType:
	var state := get_hex(col, row)
	if state:
		return state.terrain
	return WorldConstants.TileType.DEEP_WATER

func get_hex_count() -> int:
	return hex_grid.size()
