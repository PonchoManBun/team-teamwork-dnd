class_name WorldData
extends RefCounted

# Stores which chunks have been generated
var generated_chunks: Dictionary = {}  # Vector2i -> Dictionary[Vector2i, TileState]

# Stores only tiles that have been modified by the player
var modified_tiles: Dictionary = {}  # Vector2i (world coord) -> TileState

signal chunk_generated(chunk_coord: Vector2i)
signal tile_modified(world_coord: Vector2i, tile_state: TileState)
signal tile_destroyed(world_coord: Vector2i)

func has_chunk(chunk_coord: Vector2i) -> bool:
	return generated_chunks.has(chunk_coord)

func store_chunk(chunk_coord: Vector2i, tiles: Dictionary) -> void:
	generated_chunks[chunk_coord] = tiles
	chunk_generated.emit(chunk_coord)

func get_tile(world_coord: Vector2i) -> TileState:
	# Modified tiles take priority
	if modified_tiles.has(world_coord):
		return modified_tiles[world_coord]
	# Find which chunk this tile belongs to
	var chunk_coord := world_to_chunk(world_coord)
	if generated_chunks.has(chunk_coord):
		var chunk_tiles: Dictionary = generated_chunks[chunk_coord]
		var local_coord := world_to_local(world_coord)
		if chunk_tiles.has(local_coord):
			return chunk_tiles[local_coord]
	return null

func set_tile(world_coord: Vector2i, tile_state: TileState) -> void:
	tile_state.is_modified = true
	modified_tiles[world_coord] = tile_state
	tile_modified.emit(world_coord, tile_state)

func remove_tile(world_coord: Vector2i) -> void:
	modified_tiles.erase(world_coord)
	# Also remove from chunk data
	var chunk_coord := world_to_chunk(world_coord)
	if generated_chunks.has(chunk_coord):
		var local_coord := world_to_local(world_coord)
		generated_chunks[chunk_coord].erase(local_coord)
	tile_destroyed.emit(world_coord)

func get_chunk_tiles(chunk_coord: Vector2i) -> Dictionary:
	if not generated_chunks.has(chunk_coord):
		return {}
	var tiles: Dictionary = generated_chunks[chunk_coord].duplicate()
	# Overlay modified tiles
	var chunk_origin := chunk_to_world(chunk_coord)
	for x in range(WorldConstants.CHUNK_SIZE):
		for y in range(WorldConstants.CHUNK_SIZE):
			var world_coord := chunk_origin + Vector2i(x, y)
			if modified_tiles.has(world_coord):
				tiles[Vector2i(x, y)] = modified_tiles[world_coord]
	return tiles

func free_chunk(chunk_coord: Vector2i) -> void:
	generated_chunks.erase(chunk_coord)

func clear_all_chunks() -> void:
	generated_chunks.clear()

# Coordinate helpers
static func world_to_chunk(world_coord: Vector2i) -> Vector2i:
	# Use floored division for correct negative coordinate handling
	return Vector2i(
		floori(float(world_coord.x) / WorldConstants.CHUNK_SIZE),
		floori(float(world_coord.y) / WorldConstants.CHUNK_SIZE)
	)

static func world_to_local(world_coord: Vector2i) -> Vector2i:
	return Vector2i(
		posmod(world_coord.x, WorldConstants.CHUNK_SIZE),
		posmod(world_coord.y, WorldConstants.CHUNK_SIZE)
	)

static func chunk_to_world(chunk_coord: Vector2i) -> Vector2i:
	return chunk_coord * WorldConstants.CHUNK_SIZE
