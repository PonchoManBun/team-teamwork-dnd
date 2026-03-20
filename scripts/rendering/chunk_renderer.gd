class_name ChunkRenderer
extends Node2D

var chunk_coord: Vector2i
var base_layer: TileMapLayer
var transition_layer: TileMapLayer
var world_data: WorldData
var tileset: TileSet

const SOURCE_ID: int = 0  # Atlas source ID in TileSet

func _init() -> void:
	pass

func setup(coord: Vector2i, data: WorldData, ts: TileSet) -> void:
	chunk_coord = coord
	world_data = data
	tileset = ts
	_create_tile_map_layers()
	render_tiles()

func _create_tile_map_layers() -> void:
	base_layer = TileMapLayer.new()
	base_layer.tile_set = tileset
	base_layer.name = "BaseLayer"
	add_child(base_layer)

	transition_layer = TileMapLayer.new()
	transition_layer.tile_set = tileset
	transition_layer.name = "TransitionLayer"
	add_child(transition_layer)

func _variant_for_pos(world_x: int, world_y: int) -> int:
	return absi(world_x * 7 + world_y * 13) % WorldConstants.VARIANT_COUNT

# Cardinal neighbor offsets: N, E, S, W
const CARDINAL_OFFSETS: Array[Vector2i] = [
	Vector2i(0, -1),  # N
	Vector2i(1, 0),   # E
	Vector2i(0, 1),   # S
	Vector2i(-1, 0),  # W
]
# Cardinal TransDir values matching above order
const CARDINAL_DIRS: Array[int] = [
	WorldConstants.TransDir.N,
	WorldConstants.TransDir.E,
	WorldConstants.TransDir.S,
	WorldConstants.TransDir.W,
]

# Diagonal neighbor offsets: NW, NE, SE, SW
const DIAGONAL_OFFSETS: Array[Vector2i] = [
	Vector2i(-1, -1), # NW
	Vector2i(1, -1),  # NE
	Vector2i(1, 1),   # SE
	Vector2i(-1, 1),  # SW
]
# Outer corner TransDir values for diagonals
const OUTER_CORNER_DIRS: Array[int] = [
	WorldConstants.TransDir.NW_OUTER,
	WorldConstants.TransDir.NE_OUTER,
	WorldConstants.TransDir.SE_OUTER,
	WorldConstants.TransDir.SW_OUTER,
]
# Inner corner TransDir values for diagonals
const INNER_CORNER_DIRS: Array[int] = [
	WorldConstants.TransDir.NW_INNER,
	WorldConstants.TransDir.NE_INNER,
	WorldConstants.TransDir.SE_INNER,
	WorldConstants.TransDir.SW_INNER,
]
# For each diagonal index, the two adjacent cardinal indices
# NW -> N(0),W(3); NE -> N(0),E(1); SE -> S(2),E(1); SW -> S(2),W(3)
const DIAG_ADJ_CARDINALS: Array[Vector2i] = [
	Vector2i(0, 3),  # NW: N, W
	Vector2i(0, 1),  # NE: N, E
	Vector2i(2, 1),  # SE: S, E
	Vector2i(2, 3),  # SW: S, W
]

func render_tiles() -> void:
	var tiles := world_data.get_chunk_tiles(chunk_coord)
	var chunk_origin := WorldData.chunk_to_world(chunk_coord)

	for local_coord: Vector2i in tiles:
		var tile_state: TileState = tiles[local_coord]
		var world_pos := chunk_origin + local_coord
		var variant := _variant_for_pos(world_pos.x, world_pos.y)
		var atlas_coord := WorldConstants.get_base_atlas_coord(tile_state.tile_type, variant)
		base_layer.set_cell(local_coord, SOURCE_ID, atlas_coord)

		# Transitions
		_apply_transitions(local_coord, world_pos, tile_state.tile_type)

func _apply_transitions(local_coord: Vector2i, world_pos: Vector2i, tile_type: int) -> void:
	var my_priority: int = WorldConstants.TERRAIN_PRIORITY[tile_type]

	# Track which cardinal neighbors have higher priority (for inner corner logic)
	var cardinal_higher: Array[bool] = [false, false, false, false]

	# Cardinal edges
	for i in range(4):
		var neighbor_world := world_pos + CARDINAL_OFFSETS[i]
		var neighbor_state := world_data.get_tile(neighbor_world)
		if neighbor_state:
			var n_priority: int = WorldConstants.TERRAIN_PRIORITY[neighbor_state.tile_type]
			if n_priority > my_priority:
				cardinal_higher[i] = true
				var trans_coord := WorldConstants.get_transition_atlas_coord(
					neighbor_state.tile_type, CARDINAL_DIRS[i])
				transition_layer.set_cell(local_coord, SOURCE_ID, trans_coord)

	# Diagonal corners
	for i in range(4):
		var neighbor_world := world_pos + DIAGONAL_OFFSETS[i]
		var neighbor_state := world_data.get_tile(neighbor_world)
		if neighbor_state:
			var n_priority: int = WorldConstants.TERRAIN_PRIORITY[neighbor_state.tile_type]
			if n_priority > my_priority:
				var adj := DIAG_ADJ_CARDINALS[i]
				var adj_a_higher := cardinal_higher[adj.x]
				var adj_b_higher := cardinal_higher[adj.y]

				if adj_a_higher and adj_b_higher:
					# Both adjacent cardinals are also higher -> inner corner
					var trans_coord := WorldConstants.get_transition_atlas_coord(
						neighbor_state.tile_type, INNER_CORNER_DIRS[i])
					transition_layer.set_cell(local_coord, SOURCE_ID, trans_coord)
				elif not adj_a_higher and not adj_b_higher:
					# Neither adjacent cardinal is higher -> outer corner
					var trans_coord := WorldConstants.get_transition_atlas_coord(
						neighbor_state.tile_type, OUTER_CORNER_DIRS[i])
					transition_layer.set_cell(local_coord, SOURCE_ID, trans_coord)

func update_single_tile(local_coord: Vector2i) -> void:
	var world_pos := WorldData.chunk_to_world(chunk_coord) + local_coord
	var tile_state := world_data.get_tile(world_pos)
	if tile_state:
		var variant := _variant_for_pos(world_pos.x, world_pos.y)
		var atlas_coord := WorldConstants.get_base_atlas_coord(tile_state.tile_type, variant)
		base_layer.set_cell(local_coord, SOURCE_ID, atlas_coord)
		transition_layer.erase_cell(local_coord)
		_apply_transitions(local_coord, world_pos, tile_state.tile_type)
	else:
		base_layer.erase_cell(local_coord)
		transition_layer.erase_cell(local_coord)

func clear() -> void:
	if base_layer:
		base_layer.clear()
	if transition_layer:
		transition_layer.clear()
