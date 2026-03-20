class_name HexMapRenderer
extends Node2D

## Renders the strategic hex map using a TileMapLayer configured for hexagons.
## Draws all ~1,700 hexes from HexMapData.

var hex_data: HexMapData
var tile_map_layer: TileMapLayer
var hex_tileset: TileSet

const SOURCE_ID: int = 0

func setup(data: HexMapData, tileset: TileSet) -> void:
	hex_data = data
	hex_tileset = tileset
	_create_tile_map_layer()
	render_all()

	# Listen for hex updates
	hex_data.hex_updated.connect(_on_hex_updated)

func _create_tile_map_layer() -> void:
	tile_map_layer = TileMapLayer.new()
	tile_map_layer.tile_set = hex_tileset
	tile_map_layer.name = "HexTileMapLayer"
	add_child(tile_map_layer)

func render_all() -> void:
	tile_map_layer.clear()
	for coord: Vector2i in hex_data.hex_grid:
		_render_hex(coord)

func _render_hex(coord: Vector2i) -> void:
	var state := hex_data.get_hex_v(coord)
	if state == null:
		return
	var atlas_coord: Vector2i = WorldConstants.get_base_atlas_coord(state.terrain, 0)
	tile_map_layer.set_cell(coord, SOURCE_ID, atlas_coord)

func update_hex(coord: Vector2i) -> void:
	_render_hex(coord)

func _on_hex_updated(coord: Vector2i) -> void:
	_render_hex(coord)

func get_hex_at_pixel(pixel_pos: Vector2) -> Vector2i:
	return HexUtils.pixel_to_hex(pixel_pos)
